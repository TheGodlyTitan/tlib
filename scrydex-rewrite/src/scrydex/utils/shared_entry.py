from __future__ import annotations
from typing import TYPE_CHECKING, Any
from contextlib import asynccontextmanager
import asyncio

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from .shared_call import SharedCall


__all__ = (
    "SharedEntry",
)


class SharedEntry:
    """What tasks that want the same thing have in common.

    Attributes
    ----------
    lock : `asyncio.Lock`
        Held while looking for it, and until a call has started.
    latest : `SharedCall[Any]` | `None`
        The last call made for it. It stays here once it has ended, for the
        tasks that arrived before that and have not looked yet.
    """

    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.latest: SharedCall[Any] | None = None
        self._tasks = 0

    @property
    def wanted(self) -> bool:
        """Whether a task wants it now."""
        return self._tasks > 0

    @asynccontextmanager
    async def wanting(self) -> AsyncIterator[None]:
        """Count the task in, and end the call once no task is left.

        It counts from its arrival, since a call must not end while a task
        is about to wait for it.
        """
        self._tasks += 1
        try:
            yield
        finally:
            self._tasks -= 1
            if not self.wanted and self.latest is not None:
                try:
                    await self.latest.abandon()
                finally:
                    # Another may have come meanwhile.
                    if not self.wanted:
                        self.latest = None
