from __future__ import annotations
from typing import TYPE_CHECKING
from inspect import isawaitable
import asyncio
import time

from endpoint.messages import AsyncStream, Stream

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
    """Run one call to its end, blocking at each step.

    A stream opened by the last step is closed if the engine, or a hook or
    rule it calls, raises instead of returning it.
    """
    steps = exchange(runtime, call, time.sleep)
    value = None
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
    except BaseException:
        if isinstance(value, Stream):
            value.close()
        raise
    finally:
        steps.close()


async def run_async(runtime: Runtime, call: Call) -> Reply:
    """Run one call to its end, awaiting each step that needs it.

    Cancellation is not an `Exception`, so it leaves at once and is never
    mistaken for a failure worth retrying. An open stream is closed as
    `run_sync` closes one.
    """
    steps = exchange(runtime, call, asyncio.sleep)
    value = None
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
    except BaseException:
        if isinstance(value, AsyncStream):
            await value.close()
        raise
    finally:
        steps.close()
