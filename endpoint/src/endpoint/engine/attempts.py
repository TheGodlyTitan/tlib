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
    Stream,
)

from .log import LOG
from .reply import head_of
from .hops import follow_hops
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


def may_repeat(call: Call) -> bool:
    """Return whether sending this call twice is safe and possible."""
    request = call.request
    if not request.is_replayable:
        return False
    if call.retry is not None:
        return call.retry
    return request.is_idempotent or request.idempotency_key is not None
