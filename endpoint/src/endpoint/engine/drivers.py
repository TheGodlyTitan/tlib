from __future__ import annotations
from typing import TYPE_CHECKING
from inspect import isawaitable
import asyncio
import time

from .exchange import exchange

if TYPE_CHECKING:
    from .reply import Reply
    from .call import Call
    from .runtime import Runtime


__all__ = (
    "run_async",
    "run_sync",
)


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
