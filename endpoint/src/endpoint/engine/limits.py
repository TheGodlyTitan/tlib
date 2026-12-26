"""Ends a step of the engine when the call's deadline passes."""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import replace
from inspect import isawaitable
import asyncio
import time

from endpoint.errors import EndpointTimeoutError
from endpoint.messages import Stream

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from typing import Any
    from endpoint.messages import AsyncStream


__all__ = (
    "read_until",
    "run_until",
)


def run_until(action: Callable[[], Any], expires: float | None) -> Any:
    """Return what `action` gives, an awaitable one ended at `expires`.

    A blocking `action` cannot be interrupted, and runs to its end.

    Parameters
    ----------
    expires
        A time on the monotonic clock, in seconds. `None` sets no limit.

    Raises
    ------
    `EndpointTimeoutError`
        When the awaitable is, if it had not finished by then.
    """
    result = action()
    if expires is None or not isawaitable(result):
        return result
    return await_until(result, expires)


async def await_until(pending: Awaitable[Any], expires: float) -> Any:
    """Return what `pending` gives, cancelling it at `expires`."""
    limit = asyncio.timeout(expires - time.monotonic())
    try:
        async with limit:
            return await pending
    except TimeoutError as exc:
        if not limit.expired():
            raise
        # A timer may fire one tick of the clock early.
        while (left := expires - time.monotonic()) > 0:
            await asyncio.sleep(left)
        raise EndpointTimeoutError("the deadline passed") from exc


def read_until(stream: Stream | AsyncStream, expires: float | None) -> Any:
    """Return the response of `stream` with its body read by `expires`.

    A blocking one is checked as each chunk arrives.

    Raises
    ------
    `EndpointTimeoutError`
        If the body had not ended by then. The stream is closed.
    """
    if expires is None or not isinstance(stream, Stream):
        return run_until(stream.read, expires)
    chunks: list[bytes] = []
    with stream:
        for chunk in stream:
            if time.monotonic() >= expires:
                raise EndpointTimeoutError("the deadline passed")
            chunks.append(chunk)
    return replace(stream.response, content=b"".join(chunks))
