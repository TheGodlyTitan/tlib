from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import asdict
from datetime import (
    datetime,
    UTC,
)
import logging

from sqlalchemy import event

from database.repositories import PaymentHistoryRepository

from .types import TransactionEntry

if TYPE_CHECKING:
    from collections.abc import Sequence
    from database.types import AsyncSession
    from lib.types import PlayerID
    from lib.enums import (
        PaymentType,
        Currency,
    )
    from .buffer import TransactionBuffer


__all__ = (
    "TransactionService",
)


LOG = logging.getLogger(__name__)


class TransactionService:
    """
    Record every movement of currency in the game economy.

    The method chosen states the direction, and `amount` is always a
    positive magnitude. This service does not move the currency: the
    `balance` arguments take the figures `BalanceRepository` returned
    on the caller's own transaction.

    Entries stage on the service and reach the process-wide
    `TransactionBuffer` from the session's `after_commit`, so a
    rollback drops them and a buffered row does not exist until a
    flush writes it. `durable=True` writes on the caller's transaction
    instead.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        buffer:  TransactionBuffer | None = None,
    ) -> None:
        # Deferred to break the cycle with the package `__init__`,
        # which imports this module to re-export the service.
        from . import transaction_buffer

        self._payments = PaymentHistoryRepository(session)
        self._buffer   = buffer if buffer is not None else transaction_buffer()
        self._staged:  list[TransactionEntry] = []

        sync = session.sync_session
        event.listen(sync, "after_commit", self._release)
        # Soft, because the plain hook fires only where a DBAPI
        # transaction had already begun, and a movement refused before
        # any SQL would then keep its entries. Neither hook covers a
        # savepoint, and nothing records a movement inside one.
        event.listen(sync, "after_soft_rollback", self._discard)

    # ── Player To Player ──────────────────────────────────────────────────────

    async def player_to_player(
        self,
        sender_id:         PlayerID,
        recipient_id:      PlayerID,
        *,
        type:              PaymentType,
        currency:          Currency,
        amount:            int,
        sender_balance:    int,
        recipient_balance: int,
        reference:         str | None = None,
        durable:           bool = False,
    ) -> None:
        """
        Record currency moving from one player to another.

        Writes two entries, sharing one `paid_at` and naming each
        other as counterparty.

        Parameters
        ----------
        sender_balance : `int`
            The sender's balance after the debit.
        recipient_balance : `int`
            The recipient's balance after the credit.

        Raises
        ------
        `ValueError`
            If `amount` is not positive.
        """
        self._require_magnitude(amount)
        paid_at = datetime.now(UTC)

        await self._write(
            (
                TransactionEntry(
                    player_id       = sender_id,
                    type            = type,
                    currency        = currency,
                    amount          = -amount,
                    balance         = sender_balance,
                    counterparty_id = recipient_id,
                    reference       = reference,
                    paid_at         = paid_at,
                ),
                TransactionEntry(
                    player_id       = recipient_id,
                    type            = type,
                    currency        = currency,
                    amount          = amount,
                    balance         = recipient_balance,
                    counterparty_id = sender_id,
                    reference       = reference,
                    paid_at         = paid_at,
                ),
            ),
            durable = durable,
        )

    # ── Player To System ──────────────────────────────────────────────────────

    async def player_to_system(
        self,
        player_id:       PlayerID,
        *,
        type:            PaymentType,
        currency:        Currency,
        amount:          int,
        balance:         int,
        counterparty_id: PlayerID | None = None,
        reference:       str | None = None,
        durable:         bool = False,
    ) -> None:
        """
        Record currency leaving a player for the system.

        Parameters
        ----------
        balance : `int`
            Their balance after the debit.
        counterparty_id : `PlayerID` | `None`
            The person behind the movement, such as the admin who took
            it. `None` for the system itself.

        Raises
        ------
        `ValueError`
            If `amount` is not positive.
        """
        self._require_magnitude(amount)

        await self._write(
            (
                TransactionEntry(
                    player_id       = player_id,
                    type            = type,
                    currency        = currency,
                    amount          = -amount,
                    balance         = balance,
                    counterparty_id = counterparty_id,
                    reference       = reference,
                    paid_at         = datetime.now(UTC),
                ),
            ),
            durable = durable,
        )

    # ── System To Player ──────────────────────────────────────────────────────

    async def system_to_player(
        self,
        player_id:       PlayerID,
        *,
        type:            PaymentType,
        currency:        Currency,
        amount:          int,
        balance:         int,
        counterparty_id: PlayerID | None = None,
        reference:       str | None = None,
        durable:         bool = False,
    ) -> None:
        """
        Record currency reaching a player from the system.

        Parameters
        ----------
        balance : `int`
            Their balance after the credit.
        counterparty_id : `PlayerID` | `None`
            The person behind the movement, such as the admin who
            granted it. `None` for the system itself.

        Raises
        ------
        `ValueError`
            If `amount` is not positive.
        """
        self._require_magnitude(amount)

        await self._write(
            (
                TransactionEntry(
                    player_id       = player_id,
                    type            = type,
                    currency        = currency,
                    amount          = amount,
                    balance         = balance,
                    counterparty_id = counterparty_id,
                    reference       = reference,
                    paid_at         = datetime.now(UTC),
                ),
            ),
            durable = durable,
        )

    # ── Staging ───────────────────────────────────────────────────────────────

    @staticmethod
    def _require_magnitude(amount: int, /) -> None:
        """Refuse an amount that is not a positive magnitude."""
        # A zero reaching the buffer fails the whole batch it lands in,
        # and then every retry of that batch, on
        # ck_payment_history_amount_nonzero.
        if amount <= 0:
            raise ValueError(
                f"A transaction amount is a positive magnitude, got {amount}. "
                "The direction of the movement is the method, not the sign.",
            )

    async def _write(
        self,
        entries: Sequence[TransactionEntry],
        *,
        durable: bool,
    ) -> None:
        """Stage the entries, or write them on this transaction."""
        if durable:
            await self._payments.record_many([asdict(e) for e in entries])
            return

        self._staged.extend(entries)

    # ── Transaction Hooks ─────────────────────────────────────────────────────

    def _release(self, _session) -> None:
        """Move everything staged into the shared buffer, on commit."""
        if not self._staged:
            return

        self._buffer.add(*self._staged)
        self._staged.clear()

    def _discard(self, _session, _transaction=None) -> None:
        """Drop everything staged, on rollback."""
        if not self._staged:
            return

        LOG.debug(
            "Dropped %d staged transaction entries on rollback.",
            len(self._staged),
        )
        self._staged.clear()

    @property
    def staged(self) -> int:
        """How many entries are waiting for this session to commit."""
        return len(self._staged)

    # ── Flushing ──────────────────────────────────────────────────────────────

    async def flush(self, *, limit: int | None = None) -> int:
        """
        Write buffered entries in one batch, oldest first.

        The only path out of the buffer. A write that fails hands its
        entries back before raising, so the next flush retries them in
        the order the movements happened.

        Parameters
        ----------
        limit : `int` | `None`
            The most entries to write in this batch. `None` writes
            everything buffered.

        Returns
        -------
        `int`
            How many entries were written. Zero when the buffer was
            empty.
        """
        entries = self._buffer.drain(limit=limit)

        if not entries:
            return 0

        try:
            written = await self._payments.record_many(
                [asdict(entry) for entry in entries],
            )
        except Exception:
            self._buffer.restore(entries)
            raise

        LOG.debug("Wrote %d buffered transaction entries.", written)
        return written
