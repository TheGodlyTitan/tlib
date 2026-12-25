from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy import insert

from database.models import PaymentHistory
from lib.enums import PaymentType
from ..repository import AppendOnlyRepository

if TYPE_CHECKING:
    from collections.abc import (
        Collection,
        Sequence,
        Mapping,
    )
    from sqlalchemy import ColumnExpressionArgument
    from lib.enums import Currency
    from lib.types import PlayerID


__all__ = (
    "PaymentHistoryRepository",
)


class PaymentHistoryRepository(
    AppendOnlyRepository[PaymentHistory, int]
):
    """
    Data access layer for the payment log.

    Append-only: `record` writes one entry and `record_many` writes a
    batch of them, everything else reads. There is no update and no
    delete, because currency that moved cannot stop having moved. See
    `AppendOnlyRepository`.

    Reads come back newest-first, inherited from the base, which is what
    makes `limit` a filter rather than an arbitrary truncation.

    No business logic — raw data access only. Whether a player could
    afford a debit is `BalanceRepository`'s answer, and what the debit
    was for is the calling service's. This layer records the figure it
    was handed.
    """

    MODEL: ClassVar[type[PaymentHistory]] = PaymentHistory

    # ── Write ─────────────────────────────────────────────────────────────────

    async def record(
        self,
        *,
        player_id:       PlayerID,
        type:            PaymentType,
        currency:        Currency,
        amount:          int,
        balance:         int,
        counterparty_id: PlayerID | None = None,
        reference:       str | None = None,
    ) -> PaymentHistory:
        """
        Record one movement of currency.

        Named `record` rather than `create` because the log is the
        record: a caller is stating that a balance moved, not
        constructing a row it might later revise.

        Parameters
        ----------
        player_id : `PlayerID`
            Whose balance moved.
        type : `PaymentType`
            Why it moved.
        currency : `Currency`
            Which currency moved.
        amount : `int`
            How much, signed. Positive credits and negative debits;
            zero trips `ck_payment_history_amount_nonzero`, so a caller
            with nothing to report writes no row at all.
        balance : `int`
            The player's balance in that currency after the movement.
            Every balance write returns this figure, so a caller has it
            without a further read.
        counterparty_id : `PlayerID` | `None`
            The other player in the event, for a transfer. None for an
            event with no second party.
        reference : `str` | `None`
            The ID of whatever caused the movement — the print drawn,
            the item bought. None where `type` is the whole
            explanation.

        Returns
        -------
        `PaymentHistory`
            The written entry.
        """
        return await self.create(
            player_id       = player_id,
            type            = type,
            currency        = currency,
            amount          = amount,
            balance         = balance,
            counterparty_id = counterparty_id,
            reference       = reference,
        )

    async def record_many(
        self,
        entries: Sequence[Mapping[str, object]],
    ) -> int:
        """
        Record a batch of movements in one write.

        What `TransactionService` uses to drain its buffer. A core
        `insert` with a list of parameter sets rather than `add_all`,
        because the unit of work would build a mapped instance per row
        and the identities it assigns are of no use to a log nothing
        reads back. At a thousand movements a second that difference is
        the whole reason the buffer exists.

        Every mapping must carry the same keys, which is what lets the
        driver send one statement. Each is the keyword set `record`
        takes, so a column left out falls to its default, and for
        `paid_at` that means the batch's own clock rather than the
        movement's. A buffered caller carries `paid_at` per entry.

        Parameters
        ----------
        entries : `Sequence[Mapping[str, object]]`
            Column values per entry, all with identical keys.

        Returns
        -------
        `int`
            How many entries were written. Zero for an empty batch,
            which costs no query.
        """
        if not entries:
            return 0

        await self.session.execute(insert(self.MODEL), list(entries))
        return len(entries)

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _type(
        type: PaymentType | Collection[PaymentType] | None,
    ) -> tuple[ColumnExpressionArgument[bool], ...]:
        """
        Render the `type` argument as filter clauses, for one reason or
        for several.

        `_eq` cannot do both, and the two cases cannot be told apart by
        shape: `PaymentType` is a `StrEnum`, so a single member is as
        iterable as a tuple of them. The member check is what
        distinguishes them.

        Parameters
        ----------
        type : `PaymentType` | `Collection[PaymentType]` | `None`
            One reason, any of several reasons, or None for no filter.

        Returns
        -------
        `tuple[ColumnExpressionArgument[bool], ...]`
            One clause, or none when `type` is None or an empty
            collection.
        """
        if type is None:
            return ()

        if isinstance(type, PaymentType):
            return (PaymentHistory.type == type,)

        reasons = tuple(type)
        if not reasons:
            return ()

        return (PaymentHistory.type.in_(reasons),)

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_history(
        self,
        *,
        player_id: PlayerID | None = None,
        type:      PaymentType | Collection[PaymentType] | None = None,
        currency:  Currency | None = None,
        limit:     int | None = None,
        offset:    int | None = None,
    ) -> list[PaymentHistory]:
        """
        Return payment entries, newest first.

        Parameters
        ----------
        player_id : `PlayerID` | `None`
            Scope to one player. None spans every player, which is what
            an economy-wide audit wants. Note that this matches the
            player whose balance moved, so the sender's row and the
            recipient's row of one transfer are returned to different
            calls.
        type : `PaymentType` | `Collection[PaymentType]` | `None`
            Scope to one reason, or to any of several. None and an
            empty collection both span every reason.
        currency : `Currency` | `None`
            Scope to one currency. None spans every currency.
        limit : `int` | `None`
            Maximum entries. None means the whole log.
        offset : `int` | `None`
            Entries to skip first, for paging.

        Returns
        -------
        `list[PaymentHistory]`
            Matching entries, newest first, or an empty list.
        """
        return await self._fetch_where(
            *self._eq(PaymentHistory.player_id, player_id),
            *self._type(type),
            *self._eq(PaymentHistory.currency, currency),
            limit  = limit,
            offset = offset,
        )
