from __future__ import annotations
from typing import TYPE_CHECKING, Any
import asyncio

if TYPE_CHECKING:
    from collections.abc import Coroutine


__all__ = (
    "SharedCall",
)


class SharedCall[ResultT]:
    """A call that several tasks wait for.

    It has a task of its own, so cancelling one that waits does not end it.

    Attributes
    ----------
    abandoned : `bool`
        Whether it was cancelled because nobody wanted it any more.
    """

    def __init__(self, call: Coroutine[Any, Any, ResultT]) -> None:
        self.abandoned = False
        self._task     = asyncio.create_task(call)
        # If every task that waited was cancelled, nobody asks for a failure,
        # and asyncio would report it.
        self._task.add_done_callback(
            lambda task: task.cancelled() or task.exception(),
        )

    @property
    def ended(self) -> bool:
        """Whether there is a result or a failure."""
        return self._task.done()

    def result(self) -> ResultT:
        """Return what the call returned, or raise what it raised."""
        try:
            return self._task.result()
        finally:
            # The failure refers to this frame, and would hold itself.
            del self

    async def wait(self) -> None:
        """Wait until the call has ended, however it ends."""
        await asyncio.wait({self._task})

    async def abandon(self) -> None:
        """Cancel the call, and wait until it has ended.

        It may first have to store an answer that was paid for, so being
        cancelled does not cut this short. It is raised at the end.
        """
        self.abandoned = True
        self._task.cancel()
        cancelled: asyncio.CancelledError | None = None
        while not self._task.done():
            try:
                await self.wait()
            except asyncio.CancelledError as exc:
                cancelled = exc
        if cancelled is not None:
            raise cancelled
