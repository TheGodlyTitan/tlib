from __future__ import annotations
from typing import TYPE_CHECKING
from functools import partial
import time

from endpoint.errors import (
    DeadlineExceededError,
    EndpointTimeoutError,
    TransportError,
    error_class,
)
from endpoint.messages import (
    AsyncStream,
    Response,
    Stream,
)

from .log import LOG
from .reply import head_of
from .hops import follow_hops
from .limits import read_until
from .failures import with_decoder

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from .steps import Steps
    from .reply import Reply
    from .call import Call
    from .runtime import Runtime


__all__ = (
    "open_attempts",
    "may_repeat",
)


def open_attempts(
    runtime: Runtime,
    call:    Call,
    sleep:   Callable[[float], Any],
    started: float,
) -> Steps[Reply]:
    """Attempt one call until it succeeds or may not be repeated.

    A rejected stream is read to its end before it is returned, so the
    error raised for it carries a body.

    Parameters
    ----------
    started
        When the call began, on the monotonic clock, in seconds. Its
        deadline is counted from there.

    Raises
    ------
    `DeadlineExceededError`
        If the deadline passes before a response arrives, or while the
        body of a rejected stream is read.
    `TransportError`
        If the last attempt failed in transit. An attempt that ran into
        its own, shorter timeout is one.
    """
    policy  = runtime.retry
    expires = None if call.deadline is None else started + call.deadline
    timeout = call.request.timeout
    attempt = 0

    while True:
        attempt += 1
        reply:   Reply | None          = None
        failure: TransportError | None = None

        # Whether the deadline, and not the timeout, limits this attempt.
        is_cut = expires is not None and (
            timeout is None or expires - time.monotonic() <= timeout
        )
        try:
            reply = yield from follow_hops(
                runtime, call, expires, next(call.numbers),
            )
        except TransportError as exc:
            failure = exc

        head  = None if reply is None else head_of(reply)
        delay = None
        accepted = head is not None and call.accepts(head.status_code)
        if policy is not None and policy.budget is not None and (
            # A cache holds the body of a 304, so it is a success too.
            accepted or head is not None and head.status_code == 304
        ):
            policy.budget.earn()
        if not accepted and policy is not None and may_repeat(call) and (
            head is None or policy.should_retry_error(
                head,
                error_class(
                    with_decoder(runtime, head),
                    call.errors,
                    runtime.error_base,
                ),
            )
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
                if (isinstance(reply, Response)
                        or call.accepts(head.status_code)):
                    return reply
                try:
                    whole = yield partial(read_until, reply, expires)
                    return whole  # type: ignore[no-any-return]
                except TransportError as exc:
                    failure = exc
                    now     = time.monotonic()
            if expires is not None and (
                now >= expires
                or is_cut and isinstance(failure, EndpointTimeoutError)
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


def may_repeat(call: Call) -> bool:
    """Return whether sending this call twice is safe and possible."""
    request = call.request
    if not request.is_replayable:
        return False
    if call.retry is not None:
        return call.retry
    return request.is_idempotent or request.idempotency_key is not None
