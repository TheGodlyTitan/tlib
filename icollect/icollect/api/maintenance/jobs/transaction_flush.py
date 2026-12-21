from __future__ import annotations
from typing import TYPE_CHECKING
import logging

if TYPE_CHECKING:
    from typing import (
        AsyncContextManager,
        Callable,
    )
    from api.economy import (
        TransactionService,
        TransactionBuffer,
        EconomyConfig,
    )

    type EconomyProvider = Callable[
        ..., AsyncContextManager[TransactionService]
    ]


__all__ = (
    "TransactionFlushJob",
)


LOG = logging.getLogger(__name__)


class TransactionFlushJob:
    """
    Drains the shared transaction buffer on an interval.

    A failed flush leaves its entries buffered, so the next interval
    retries them in order.

    Parameters
    ----------
    economy : `EconomyProvider`
        Opens a `TransactionService` over the buffer it is handed.
    config : `EconomyConfig`
        The flush interval and the batch ceiling.
    buffer : `TransactionBuffer`
        The buffer to drain.
    """

    def __init__(
        self,
        economy: EconomyProvider,
        config:  EconomyConfig,
        buffer:  TransactionBuffer,
    ) -> None:
        self._economy = economy
        self._config  = config
        self._buffer  = buffer

    # ── The Job ───────────────────────────────────────────────────────────────

    async def run(self) -> None:
        """
        Write at most `max_batch` entries, logging a failure or a
        remaining backlog.

        Silent when the buffer was empty.
        """
        await self._flush_quietly(limit=self._config.max_batch)

    async def drain(self) -> None:
        """Write everything buffered, bounded by nothing."""
        await self._flush_quietly(limit=None)

    async def _flush_quietly(self, *, limit: int | None) -> None:
        """
        Flush, logging a failure rather than raising it.

        Parameters
        ----------
        limit : `int` | `None`
            The most entries to write. `None` writes everything.
        """
        try:
            await self.flush(limit=limit)
        except Exception:
            LOG.exception(
                "Transaction flush failed, %d entries still pending.",
                self._buffer.pending,
            )
            return

        pending = self._buffer.pending
        if pending:
            LOG.warning(
                "Transaction buffer still holds %d entries after a flush "
                "of %d, consider raising max_batch or lowering "
                "flush_seconds.",
                pending,
                self._config.max_batch,
            )

    # ── Flush ─────────────────────────────────────────────────────────────────

    async def flush(self, *, limit: int | None = None) -> int:
        """
        Write buffered entries in one batch.

        Parameters
        ----------
        limit : `int` | `None`
            The most entries to write. `None` writes everything
            buffered.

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
        async with self._economy(buffer=self._buffer) as service:
            return await service.flush(limit=limit)
