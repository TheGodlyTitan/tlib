from __future__ import annotations
from typing import TYPE_CHECKING, Any
from weakref import WeakValueDictionary

from .shared_call import SharedCall
from .shared_entry import SharedEntry

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine


__all__ = (
    "SharedCalls",
)


class SharedCalls:
    """Lets tasks that want the same thing make one call for it.

    Parameters
    ----------
    own : `tuple[type[Exception], ...]`
        Failures that concern only the task that made the call. The others
        then make their own.
    """

    def __init__(self, own: tuple[type[Exception], ...] = ()) -> None:
        self._own     = own
        self._entries = WeakValueDictionary[str, SharedEntry]()

    async def run[FoundT, ResultT](
        self,
        key:  str,
        find: Callable[[], Awaitable[FoundT | None]],
        call: Callable[[], Coroutine[Any, Any, ResultT]],
        *,
        take: bool = False,
    ) -> FoundT | ResultT:
        """Return what `find` finds, or make the call.

        A task that arrives during a call waits for it, then looks again,
        since the result may lack what this task needs. If the call fails,
        every task that was waiting raises the same failure.

        Parameters
        ----------
        key
            Names what is wanted. Every call with one key returns the same
            type.
        find
            Returns what is already held, or `None`. Others wait while it
            runs, so it must not use the network.
        call
            Gets it, and leaves it where `find` looks.
        take
            Whether a task that waited takes the result as it is, and does
            not look again.
        """
        entry = self._entries.setdefault(key, SharedEntry())
        async with entry.wanting():
            return await self._answer(entry, find, call, take)

    async def offer[ResultT](
        self, key: str, call: Callable[[], Coroutine[Any, Any, ResultT]],
    ) -> ResultT:
        """Make the call whatever others do.

        The tasks that `run` the same key meanwhile wait for it.
        """
        entry = self._entries.get(key)
        if entry is not None and entry.wanted:
            return await call()

        async def nothing() -> None:
            return None

        return await self.run(key, nothing, call)

    async def _answer[FoundT, ResultT](
        self,
        entry: SharedEntry,
        find:  Callable[[], Awaitable[FoundT | None]],
        call:  Callable[[], Coroutine[Any, Any, ResultT]],
        take:  bool,
    ) -> FoundT | ResultT:
        shared: SharedCall[ResultT] | None = None
        # A call that ended before this task came says nothing about now.
        passed = entry.latest
        if passed is not None and not passed.ended:
            passed = None

        try:
            while True:
                async with entry.lock:
                    # Read before looking, or the result of a call that ends
                    # meanwhile would be missed.
                    shared = entry.latest
                    found  = await find()
                    if found is not None:
                        return found
                    leading = shared is passed
                    if leading:
                        shared = entry.latest = SharedCall(call())
                assert shared is not None
                await shared.wait()
                passed = shared
                if shared.abandoned:
                    continue
                try:
                    result: ResultT = shared.result()
                except self._own:
                    if leading:
                        raise
                else:
                    if leading or take:
                        return result
        finally:
            # A failure refers to this frame, and would hold itself.
            shared = passed = None
