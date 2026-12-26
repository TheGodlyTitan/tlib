"""How a shared call ends when nobody wants it any more."""
from __future__ import annotations
from typing import Any
import asyncio
import gc

import pytest

from scrydex.utils import SharedCalls
from scrydex.utils.shared_call import SharedCall


class Call:
    """A call that needs a while to end once it is cancelled."""

    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.ending  = asyncio.Event()
        self.end     = asyncio.Event()
        self.failure: Exception | None = None

    async def __call__(self) -> str:
        self.started.set()
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            self.ending.set()
            await self.end.wait()
            if self.failure is not None:
                raise self.failure from None
            raise
        return "bought"


async def nothing() -> None:
    return None


@pytest.fixture
async def pair() -> tuple[Call, asyncio.Task[str]]:
    """A call its first task gave up, and one that found what it wants."""
    calls, call = SharedCalls(), Call()
    first       = asyncio.create_task(calls.run("key", nothing, call))
    await call.started.wait()
    may_look = asyncio.Event()

    async def look() -> str:
        await may_look.wait()
        return "found"

    second = asyncio.create_task(calls.run("key", look, call))
    await asyncio.sleep(0)
    first.cancel()
    await asyncio.wait({first})
    # The second may still want the call.
    assert not call.ending.is_set()
    may_look.set()
    await call.ending.wait()
    return call, second


async def test_the_last_task_keeps_what_it_found(pair: Any):
    call, second = pair
    call.end.set()
    assert await second == "found"


async def test_a_task_cancelled_while_the_call_ends_is_cancelled(pair: Any):
    call, second = pair
    second.cancel()
    await asyncio.sleep(0)
    # It waits all the same.
    assert not second.done()
    call.end.set()
    await asyncio.wait({second})
    assert second.cancelled()


async def test_a_failure_nobody_waits_for_is_not_reported(pair: Any):
    reported: list[Any] = []
    asyncio.get_running_loop().set_exception_handler(
        lambda loop, context: reported.append(context),
    )
    call, second = pair
    call.failure    = ValueError("too late")
    call.end.set()
    assert await second == "found"
    del call, second, pair
    gc.collect()
    await asyncio.sleep(0)
    assert reported == []


async def test_a_failure_whose_only_task_was_cancelled_is_not_reported():
    reported: list[Any] = []
    asyncio.get_running_loop().set_exception_handler(
        lambda loop, context: reported.append(context),
    )

    async def fail() -> None:
        raise ValueError("no")

    call = SharedCall(fail())
    await call.wait()
    del call
    gc.collect()
    await asyncio.sleep(0)
    assert reported == []
