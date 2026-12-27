from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import replace
from functools import partial
from inspect import iscoroutine
import time

from endpoint.errors import (
    ResponseDecodingError,
    DeadlineExceededError,
    ConfigurationError,
    TransportError,
)
from endpoint.auth import ExpiringAuth, RenewableAuth
from endpoint.messages import (
    AsyncStream,
    same_origin,
    Response,
    Stream,
)

from .log import LOG
from .reply import head_of
from .limits import read_until, run_until
from .call_context import CallContext
from .attempt_event import AttemptEvent
from .redirects import leave_origin, redirect_request

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from endpoint.messages import Request
    from .steps import Steps
    from .reply import Reply
    from .call import Call
    from .runtime import Runtime


__all__ = (
    "limit_timeout",
    "follow_hops",
    "is_refused",
)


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
        yield from run_before_send(runtime, call, request, expires, attempt)
        if signed:
            yield from renew_early(runtime)

        outgoing = limit_timeout(request, expires)
        context  = describe(call, attempt, outgoing)
        if runtime.on_request is not None:
            runtime.on_request(outgoing)
        seen = runtime.renewal.count
        if signed and runtime.auth is not None:
            outgoing = runtime.auth.apply(outgoing)
        if call.sent is not None:
            call.sent[:] = (outgoing,)

        reply = yield from send_observed(
            runtime, send, outgoing, context, expires,
        )
        head  = head_of(reply)

        if (signed and not renewed and is_refused(call, request, head)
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
            return reply

        if isinstance(reply, (Stream, AsyncStream)):
            yield reply.close
        if not same_origin(request.url, following.url):
            signed    = False
            following = leave_origin(following)
        request    = following
        remaining -= 1


def run_before_send(
    runtime: Runtime,
    call:    Call,
    request: Request,
    expires: float | None,
    attempt: int,
) -> Steps[None]:
    """Run the client's `before_send`, where it has one, by the deadline.

    Raises
    ------
    `ConfigurationError`
        If a blocking client is given one that must be awaited.
    """
    if runtime.before_send is None:
        return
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


def renew_early(runtime: Runtime) -> Steps[None]:
    """Renew credentials that say they need it before they are used."""
    if not isinstance(runtime.auth, ExpiringAuth):
        return
    # Read first: another call may renew them in between.
    seen = runtime.renewal.count
    if runtime.auth.needs_refresh():
        yield from runtime.renewal.renew(runtime.auth, None, seen)


def send_observed(
    runtime:  Runtime,
    send:     Callable[[Request], Any],
    outgoing: Request,
    context:  CallContext,
    expires:  float | None,
) -> Steps[Reply]:
    """Send one request, telling the client's hooks how it went.

    Parameters
    ----------
    context
        What `on_attempt` is told. Its request is logged, as `outgoing` may
        hold a credential.
    """
    started = time.monotonic()
    try:
        reply: Reply = yield partial(
            run_until, partial(send, outgoing), expires,
        )
    except (TransportError, ResponseDecodingError) as exc:
        LOG.debug("%s failed: %s", context.request, type(exc).__name__)
        if runtime.on_attempt is not None:
            elapsed = time.monotonic() - started
            runtime.on_attempt(AttemptEvent(context, None, exc, elapsed))
        raise

    head    = head_of(reply)
    elapsed = time.monotonic() - started
    LOG.debug("%s -> %d in %.3fs", context.request, head.status_code, elapsed)
    if runtime.on_attempt is not None:
        runtime.on_attempt(
            AttemptEvent(context, head.status_code, None, elapsed),
        )
    if runtime.on_response is not None:
        runtime.on_response(head)
    return reply


def is_refused(call: Call, request: Request, head: Response) -> bool:
    """Return whether `request` was refused a login and can be sent again."""
    return (
        head.status_code == 401
        and not call.accepts(401)
        and request.is_replayable
    )


def describe(call: Call, attempt: int, request: Request) -> CallContext:
    """Return what a hook is told about one request of a call."""
    return CallContext(
        operation = call.operation,
        template  = call.template,
        call_id   = call.call_id,
        attempt   = attempt,
        request   = request,
    )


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
