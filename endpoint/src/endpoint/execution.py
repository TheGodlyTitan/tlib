"""Holds the engine that carries one call from request to response.

The engine is a generator yielding steps: thunks that send a request,
wait, or touch the cache. `run_sync` calls each one and `run_async` also
awaits what it returns, so retries, redirects, deadlines and caching are
written once and behave the same in both modes.

A call contains attempts, and an attempt contains hops. The deadline
covers the call, a retry repeats an attempt, and credentials are applied
afresh at every hop.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, replace
from base64 import b64decode, b64encode
from urllib.parse import urljoin
from inspect import isawaitable
from functools import partial
import asyncio
import json
import logging
import time

from .errors import (
    DeadlineExceededError,
    EndpointTimeoutError,
    ConfigurationError,
    TransportError,
)
from .auth import (
    CREDENTIAL_HEADERS,
    same_origin,
)
from .cache import request_key
from .streaming import (
    AsyncStream,
    Stream,
)
from .request import OpMethod
from .response import Response

if TYPE_CHECKING:
    from collections.abc import Generator, Callable
    from typing import Any
    from .request import Request
    from .runtime import Runtime


__all__ = (
    "REDIRECT_STATUSES",
    "strip_credentials",
    "redirect_request",
    "limit_timeout",
    "open_attempts",
    "follow_hops",
    "write_entry",
    "may_repeat",
    "read_entry",
    "run_async",
    "exchange",
    "run_sync",
    "head_of",
    "Reply",
    "Steps",
    "Call",
    "Step",
    "LOG",
)


LOG = logging.getLogger("endpoint")


REDIRECT_STATUSES: frozenset[int] = frozenset({301, 302, 303, 307, 308})
"""Statuses whose ``Location`` names where to go instead."""


type Step = Callable[[], Any]
"""One action the engine asks its driver to perform."""


type Reply = Response | Stream | AsyncStream
"""What a transport hands back: a whole response, or an open one."""


type Steps[T] = Generator[Step, Any, T]
"""A generator of steps, resumed with each step's result."""


@dataclass(frozen=True, slots=True)
class Call:
    """One logical call, however many attempts it takes.

    Attributes
    ----------
    accepts : `Callable[[int], bool]`
        Whether a status is this call's success case.
    signed : `bool`
        Whether to apply the client's credentials.
    retry : `bool` | `None`
        Whether a retry policy may repeat this call. `None` asks whether
        the request is idempotent.
    deadline : `float` | `None`
        Seconds the whole call may take. `None` sets no limit.
    is_stream : `bool`
        Whether to hand back an open response instead of a whole one.
    """

    request:   Request
    accepts:   Callable[[int], bool]
    signed:    bool         = True
    retry:     bool | None  = None
    deadline:  float | None = None
    is_stream: bool         = False

    def without_credentials(self) -> Call:
        """Return this call unsigned, its credential headers removed."""
        bare = strip_credentials(self.request)
        return replace(self, request=bare, signed=False)


# ── Drivers ──────────────────────────────────────────────────────────────────

def run_sync(runtime: Runtime, call: Call) -> Reply:
    """Run one call to its end, blocking at each step."""
    steps = exchange(runtime, call, time.sleep)
    try:
        step = next(steps)
        while True:
            try:
                value = step()
            except Exception as exc:
                step = steps.throw(exc)
            else:
                step = steps.send(value)
    except StopIteration as done:
        return done.value  # type: ignore[no-any-return]
    finally:
        steps.close()


async def run_async(runtime: Runtime, call: Call) -> Reply:
    """Run one call to its end, awaiting each step that needs it.

    Cancellation is not an `Exception`, so it leaves at once and is never
    mistaken for a failure worth retrying.
    """
    steps = exchange(runtime, call, asyncio.sleep)
    try:
        step = next(steps)
        while True:
            try:
                value = step()
                if isawaitable(value):
                    value = await value
            except Exception as exc:
                step = steps.throw(exc)
            else:
                step = steps.send(value)
    except StopIteration as done:
        return done.value  # type: ignore[no-any-return]
    finally:
        steps.close()


# ── The Engine ───────────────────────────────────────────────────────────────

def exchange(
    runtime: Runtime,
    call:    Call,
    sleep:   Callable[[float], Any],
) -> Steps[Reply]:
    """Send one call, revalidating a cached copy where one exists.

    A cache is consulted for GET requests alone, and never answers by
    itself: the stored validator is sent, and the stored body is used
    only when the API replies 304. A caller sending its own
    ``If-None-Match`` bypasses the cache and sees the 304.
    """
    request = call.request
    cache   = runtime.cache
    names   = {name.lower() for name in request.headers}

    if (cache is None or call.is_stream or request.method != OpMethod.GET
            or "if-none-match" in names):
        return (yield from open_attempts(runtime, call, sleep))

    # Keyed as signed: two users may hold the same ETag for different bodies.
    signed = request
    if call.signed and runtime.auth is not None:
        signed = runtime.auth.apply(request)
    key   = request_key(signed)
    saved = read_entry((yield partial(cache.get, key)))
    if saved is not None:
        validated = request.with_headers({"If-None-Match": saved.etag or ""})
        call      = replace(call, request=validated)

    reply = yield from open_attempts(runtime, call, sleep)
    head  = head_of(reply)

    if saved is not None and head.status_code == 304:
        return replace(
            saved,
            headers = {**saved.headers, **head.headers},
            request = head.request,
            elapsed = head.elapsed,
        )
    if head.status_code == 200 and head.etag:
        yield partial(cache.set, key, write_entry(head))
    return reply


def open_attempts(
    runtime: Runtime,
    call:    Call,
    sleep:   Callable[[float], Any],
) -> Steps[Reply]:
    """Attempt one call until it succeeds or may not be repeated.

    A rejected stream is read to its end before it is returned, so the
    error raised for it carries a body.

    Raises
    ------
    `DeadlineExceededError`
        If the deadline passes before a response arrives.
    `TransportError`
        If the last attempt failed in transit.
    """
    policy  = runtime.retry
    expires = None if call.deadline is None else (
        time.monotonic() + call.deadline
    )
    attempt = 0

    while True:
        attempt += 1
        reply:   Reply | None          = None
        failure: TransportError | None = None
        try:
            reply = yield from follow_hops(runtime, call, expires)
        except TransportError as exc:
            failure = exc

        head  = None if reply is None else head_of(reply)
        delay = None
        if head is not None and call.accepts(head.status_code):
            if policy is not None and policy.budget is not None:
                policy.budget.earn()
        elif policy is not None and may_repeat(call) and (
            head is None or policy.should_retry(head)
        ):
            delay = policy.next_delay(attempt, head)

        now = time.monotonic()
        if delay is not None and expires is not None:
            if now + delay >= expires:
                delay = None
        if delay is not None and policy is not None and (
            policy.budget is not None and not policy.budget.spend()
        ):
            delay = None

        if delay is None:
            if reply is not None and head is not None:
                if call.is_stream and not call.accepts(head.status_code):
                    return (yield reply.read)  # type: ignore[union-attr, no-any-return]
                return reply
            if expires is not None and (
                now >= expires or isinstance(failure, EndpointTimeoutError)
            ):
                raise DeadlineExceededError(
                    f"{call.request} did not finish within {call.deadline}s, "
                    f"after {attempt} attempt(s)",
                ) from failure
            assert failure is not None
            raise failure

        if isinstance(reply, (Stream, AsyncStream)):
            yield reply.close
        LOG.info(
            "retrying %s after attempt %d in %.2fs", call.request, attempt, delay,
        )
        yield partial(sleep, delay)


def follow_hops(
    runtime: Runtime,
    call:    Call,
    expires: float | None,
) -> Steps[Reply]:
    """Make one attempt, following as many redirects as the client allows.

    Credentials go to the origin the call was addressed to. The first
    hop off it drops them for the rest of the chain, a later hop back
    included, since by then another host has chosen the URL.

    Raises
    ------
    `ConfigurationError`
        If a stream is asked of a transport that cannot open one.
    """
    request = call.request
    signed  = call.signed
    send    = getattr(
        runtime.transport,
        "stream" if call.is_stream else "send",
        None,
    )
    if send is None:
        raise ConfigurationError(
            f"{type(runtime.transport).__name__} has no stream(); an "
            f"operation returning a stream needs a transport that has one",
        )

    remaining = runtime.max_redirects
    while True:
        outgoing = limit_timeout(request, expires)
        if runtime.on_request is not None:
            runtime.on_request(outgoing)
        if signed and runtime.auth is not None:
            outgoing = runtime.auth.apply(outgoing)

        started = time.monotonic()
        try:
            reply = yield partial(send, outgoing)
        except TransportError as exc:
            LOG.debug("%s failed: %s", request, type(exc).__name__)
            raise

        head = head_of(reply)
        LOG.debug(
            "%s -> %d in %.3fs",
            request, head.status_code, time.monotonic() - started,
        )
        if runtime.on_response is not None:
            runtime.on_response(head)

        following = redirect_request(request, head) if remaining else None
        if following is None:
            return reply  # type: ignore[no-any-return]

        if isinstance(reply, (Stream, AsyncStream)):
            yield reply.close
        if not same_origin(request.url, following.url):
            signed    = False
            following = strip_credentials(following)
        request    = following
        remaining -= 1


def redirect_request(request: Request, response: Response) -> Request | None:
    """Return the request a redirect asks for, or `None` to stop here.

    GET and HEAD follow every redirect status. Any other method follows
    303 alone, as a GET, because the rest would send a mutation to an
    address its caller never named.
    """
    location = response.headers.get("location")
    if location is None or response.status_code not in REDIRECT_STATUSES:
        return None

    url = urljoin(request.url, location)
    if not url.lower().startswith(("http://", "https://")):
        return None
    if request.method in (OpMethod.GET, OpMethod.HEAD):
        return replace(request, url=url, params=())
    if response.status_code != 303:
        return None

    headers = {
        name: value for name, value in request.headers.items()
        if name.lower() != "content-type"
    }
    return replace(
        request,
        method  = OpMethod.GET,
        url     = url,
        params  = (),
        headers = headers,
        content = None,
        files   = None,
    )


def strip_credentials(request: Request) -> Request:
    """Return `request` without any header in `CREDENTIAL_HEADERS`."""
    headers = {
        name: value for name, value in request.headers.items()
        if name.lower() not in CREDENTIAL_HEADERS
    }
    return replace(request, headers=headers)


def limit_timeout(request: Request, expires: float | None) -> Request:
    """Return `request` with its timeout cut to what the deadline leaves.

    Raises
    ------
    `DeadlineExceededError`
        If nothing is left.

    Notes
    -----
    HTTPX applies a timeout to each network operation, so a response
    trickling in steadily may outlast the deadline.
    """
    if expires is None:
        return request
    left = expires - time.monotonic()
    if left <= 0:
        raise DeadlineExceededError(f"{request} ran out of time")
    timeout = left if request.timeout is None else min(left, request.timeout)
    return replace(request, timeout=timeout)


def may_repeat(call: Call) -> bool:
    """Return whether sending this call twice is safe and possible."""
    request = call.request
    if not request.is_replayable:
        return False
    if call.retry is not None:
        return call.retry
    return request.is_idempotent or request.idempotency_key is not None


def head_of(reply: Reply) -> Response:
    """Return the status and headers of either kind of reply."""
    return reply if isinstance(reply, Response) else reply.response


# ── Cache Entries ────────────────────────────────────────────────────────────

def write_entry(response: Response) -> bytes:
    """Return one response as the bytes a cache stores.

    ``Set-Cookie`` is left out, so a session never reaches the store.
    """
    headers = {k: v for k, v in response.headers.items() if k != "set-cookie"}
    return json.dumps({
        "headers": headers,
        "content": b64encode(response.content).decode("ascii"),
    }).encode("utf-8")


def read_entry(stored: bytes | None) -> Response | None:
    """Return the response one cache entry holds, or `None`.

    An entry that does not parse reads as absent, so a store shared with
    something else costs a request instead of a failure.
    """
    if stored is None:
        return None
    try:
        entry    = json.loads(stored)
        response = Response(
            status_code = 200,
            headers     = dict(entry["headers"]),
            content     = b64decode(entry["content"]),
        )
    except (ValueError, KeyError, TypeError):
        return None
    return response if response.etag else None
