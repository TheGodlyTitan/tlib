from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urljoin, urlsplit
from dataclasses import replace
from ipaddress import IPv4Address, IPv6Address
from functools import partial
from inspect import iscoroutine
import time
import re

from endpoint.errors import (
    DeadlineExceededError,
    ConfigurationError,
    TransportError,
)
from endpoint.auth import ExpiringAuth, RenewableAuth
from endpoint.messages import (
    AsyncStream,
    same_origin,
    HTTPMethod,
    Response,
    Stream,
)

from .log import LOG
from .reply import head_of
from .call import strip_credentials
from .limits import read_until, run_until
from .call_context import CallContext
from .attempt_event import AttemptEvent

if TYPE_CHECKING:
    from endpoint.messages import Request
    from .steps import Steps
    from .reply import Reply
    from .call import Call
    from .runtime import Runtime


__all__ = (
    "REDIRECT_STATUSES",
    "redirect_request",
    "BODY_HEADERS",
    "limit_timeout",
    "reads_once",
    "follow_hops",
)


REDIRECT_STATUSES: frozenset[int] = frozenset({301, 302, 303, 307, 308})
"""Statuses whose ``Location`` names where to go instead."""

BODY_HEADERS: frozenset[str] = frozenset({
    "content-disposition",
    "content-digest",
    "content-encoding",
    "content-language",
    "content-length",
    "content-location",
    "content-md5",
    "content-range",
    "content-type",
    "digest",
    "last-modified",
    "repr-digest",
    "transfer-encoding",
})
"""Headers that describe a body, so a request without one sends none."""

DOTTED = re.compile(r"[0-9]+(?:\.[0-9]+){3}")
"""A host HTTPX reads as an IPv4 address."""


def follow_hops(
    runtime: Runtime,
    call:    Call,
    expires: float | None,
    attempt: int,
) -> Steps[Reply]:
    """Make one attempt, following as many redirects as the client allows.

    Credentials go to the origin the call was addressed to. The first
    hop off it drops them for the rest of the chain, a later hop back
    included, since by then another host has chosen the URL. A ``Host``
    header is dropped with them. The reply is cacheable only if every hop's
    was. A redirect the call accepts as its success is returned.

    A signed request answered with a 401 is sent once more, where the
    credentials can be renewed and the body can be read again. The first was
    refused, so a mutation is not made twice. Credentials that say they need
    it are renewed before a request is signed.

    Parameters
    ----------
    attempt
        The number of this attempt, for the hooks.

    Raises
    ------
    `ConfigurationError`
        If a stream is asked of a transport that cannot open one, or a
        blocking client is given a `before_send` that must be awaited.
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
    cacheable = True
    renewed   = False
    while True:
        if call.reached is not None:
            call.reached[:] = (request.url,)
        if runtime.before_send is not None:
            limited = limit_timeout(request, expires)
            waited  = yield partial(
                run_until,
                partial(runtime.before_send, describe(call, attempt, limited)),
                expires,
            )
            if iscoroutine(waited):
                waited.close()
                raise ConfigurationError(
                    "before_send returned a coroutine, which a blocking "
                    "client cannot await",
                )
        if signed and isinstance(runtime.auth, ExpiringAuth):
            # Read first: another call may renew them in between.
            seen = runtime.renewal.count
            if runtime.auth.needs_refresh():
                yield from runtime.renewal.renew(runtime.auth, None, seen)

        outgoing = limit_timeout(request, expires)
        context  = describe(call, attempt, outgoing)
        if runtime.on_request is not None:
            runtime.on_request(outgoing)
        seen = runtime.renewal.count
        if signed and runtime.auth is not None:
            outgoing = runtime.auth.apply(outgoing)
        if call.sent is not None:
            call.sent[:] = (outgoing,)

        started = time.monotonic()
        try:
            reply = yield partial(run_until, partial(send, outgoing), expires)
        except TransportError as exc:
            LOG.debug("%s failed: %s", request, type(exc).__name__)
            if runtime.on_attempt is not None:
                elapsed = time.monotonic() - started
                runtime.on_attempt(AttemptEvent(context, None, exc, elapsed))
            raise

        head    = head_of(reply)
        elapsed = time.monotonic() - started
        LOG.debug("%s -> %d in %.3fs", request, head.status_code, elapsed)
        if runtime.on_attempt is not None:
            runtime.on_attempt(
                AttemptEvent(context, head.status_code, None, elapsed),
            )
        if runtime.on_response is not None:
            runtime.on_response(head)

        if (head.status_code == 401 and signed and not renewed
                and not call.accepts(401) and request.is_replayable
                and isinstance(runtime.auth, RenewableAuth)):
            if not isinstance(reply, Response):
                reply = yield partial(read_until, reply, expires)
            renewed = yield from runtime.renewal.renew(
                runtime.auth, reply, seen,
            )
            if renewed:
                continue

        cacheable = cacheable and head.cacheable
        following = None
        if remaining and not call.accepts(head.status_code):
            following = redirect_request(request, head)
        if following is None:
            if isinstance(reply, Response) and not cacheable:
                return replace(reply, cacheable=False)
            return reply  # type: ignore[no-any-return]

        if isinstance(reply, (Stream, AsyncStream)):
            yield reply.close
        if not same_origin(request.url, following.url):
            signed    = False
            following = strip_credentials(following)
            # It names the first server, not the one asked next.
            following = replace(following, headers={
                name: value for name, value in following.headers.items()
                if name.lower() != "host"
            })
        request    = following
        remaining -= 1


def describe(call: Call, attempt: int, request: Request) -> CallContext:
    """Return what a hook is told about one request of a call."""
    return CallContext(
        operation = call.operation,
        template  = call.template,
        call_id   = call.call_id,
        attempt   = attempt,
        request   = request,
    )


def redirect_request(request: Request, response: Response) -> Request | None:
    """Return the request a redirect asks for, or `None` to stop here.

    GET and HEAD follow every redirect status. Any other method follows
    303 alone, as a GET, because the rest would send a mutation to an
    address its caller never named. That GET has neither the body nor any
    of `BODY_HEADERS`. An address that does not parse, whose port is not a
    number or whose IP address cannot exist is not followed, nor is a GET
    or HEAD whose body cannot be read again.
    """
    location = response.headers.get("location")
    if location is None or response.status_code not in REDIRECT_STATUSES:
        return None

    try:
        url  = urljoin(request.url, location)
        host = urlsplit(url).netloc.rpartition("@")[2]
        port = host.rpartition("]")[2].partition(":")[2]
        if port:
            # As HTTPX reads it, which takes ``+80`` and ``-1`` too.
            int(port)
        # HTTPX refuses these as the next request is built, where the error
        # would blame the caller.
        name = urlsplit(url).hostname or ""
        if host.startswith("["):
            IPv6Address(name)
        elif DOTTED.fullmatch(name):
            IPv4Address(name)
    except ValueError:
        return None
    if not url.lower().startswith(("http://", "https://")):
        return None
    if request.method in (HTTPMethod.GET, HTTPMethod.HEAD):
        if not isinstance(request.content, (bytes, type(None))) or any(
            reads_once(item)
            for _, part in request.files or ()
            for item in (part if isinstance(part, tuple) else (part,))
        ):
            return None
        return replace(request, url=url, params=())
    if response.status_code != 303:
        return None

    headers = {
        name: value for name, value in request.headers.items()
        if name.lower() not in BODY_HEADERS
    }
    return replace(
        request,
        method  = HTTPMethod.GET,
        url     = url,
        params  = (),
        headers = headers,
        content = None,
        files   = None,
    )


def reads_once(item: object) -> bool:
    """Return whether `item` is a reader that cannot be rewound."""
    if not hasattr(item, "read"):
        return False
    # A file object has `seek` even where it cannot be used.
    seekable = getattr(item, "seekable", None)
    return not (hasattr(item, "seek") if seekable is None else seekable())


def limit_timeout(request: Request, expires: float | None) -> Request:
    """Return `request` with its timeout cut to what the deadline leaves.

    Raises
    ------
    `DeadlineExceededError`
        If nothing is left.

    Notes
    -----
    HTTPX applies a timeout to each network operation, so a transport also
    needs `expires` to stop a response that trickles in.
    """
    if expires is None:
        return request
    left = expires - time.monotonic()
    if left <= 0:
        raise DeadlineExceededError(f"{request} ran out of time")
    timeout = left if request.timeout is None else min(left, request.timeout)
    return replace(request, timeout=timeout, expires=expires)
