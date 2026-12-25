from __future__ import annotations
from typing import TYPE_CHECKING
import logging

if TYPE_CHECKING:
    from typing import (
        AsyncContextManager,
        Callable,
    )
    from api.draw import (
        DrawService,
        DrawBuffer,
    )

    type DrawProvider = Callable[..., AsyncContextManager[DrawService]]


__all__ = (
    "DrawFlushJob",
)


LOG = logging.getLogger(__name__)


class DrawFlushJob:
    """
    Drains the shared draw buffer on an interval.

    A failed flush leaves its entries buffered, so the next interval
    retries them in order. Every flush writes the whole buffer; there
    is no batch ceiling.

    Parameters
    ----------
    draw : `DrawProvider`
        Opens a `DrawService` over the buffer it is handed.
    buffer : `DrawBuffer`
        The buffer to drain.
    """

    def __init__(
        self,
        draw:   DrawProvider,
        buffer: DrawBuffer,
    ) -> None:
        self._draw   = draw
        self._buffer = buffer

    # ── The Job ───────────────────────────────────────────────────────────────

    async def run(self) -> None:
        """
        Write what is buffered, logging a failure and nothing else.

        Silent when the buffer was empty.
        """
        await self._flush_quietly()

    async def drain(self) -> None:
        """Write everything buffered, once, on shutdown."""
        await self._flush_quietly()

    async def _flush_quietly(self) -> None:
        """Flush, logging a failure rather than raising it."""
        try:
            await self.flush()
        except Exception:
            LOG.exception(
                "Draw flush failed, %d entries still pending.",
                self._buffer.pending,
            )

    # ── Flush ─────────────────────────────────────────────────────────────────

    async def flush(self) -> int:
        """
        Write every buffered entry in one batch.

        Returns
        -------
        `int`
            How many entries were written, zero if none were buffered.

        Raises
        ------
        `Exception`
            Whatever the write raised. The entries are back in the
            buffer by then.
        """
        async with self._draw(buffer=self._buffer) as service:
            return await service.flush()
