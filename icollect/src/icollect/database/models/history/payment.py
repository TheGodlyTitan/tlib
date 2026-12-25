from __future__ import annotations
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    BigInteger,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from lib.enums import (
    PaymentType,
    Currency,
)

from ..declarative import Base
from ..columns import (
    UTCDateTime,
    StringEnum,
)
from ..mixins import HistoryLog


__all__ = (
    "PaymentHistory",
)


class PaymentHistory(
    Base,
    HistoryLog,
):
    """
    Immutable log of every movement of currency.

    One row per player per currency per event, written at the moment the
    balance changed and never updated. Every column is a plain value —
    see `HistoryLog` for why a log holds no foreign keys and no
    relationships. A row here outlives the player whose balance it
    describes, the other player in a transfer, and the shop item it
    paid for.

    Direction is the sign of `amount`
    ---------------------------------
    A credit is positive and a debit is negative, and `type` names only
    the reason. So a transfer is two rows, both `TRANSFER`: the sender's
    for `-n` naming the recipient as counterparty, the recipient's for
    `+n` naming the sender. Reading one player's transfers is then one
    filter on `type`, and summing their `amount` gives their net
    position in that currency without a second query to work out which
    side of each event they were on. See `PaymentType`.

    `amount == 0` is rejected rather than stored. A log records that
    something happened, and crediting nothing did not — the writers all
    skip a zero rather than producing a row that says a balance changed
    by nothing.

    Why the resulting balance is recorded
    -------------------------------------
    `balance` is the player's balance in that currency immediately after
    the movement, and it is not recoverable afterwards. Replaying the
    log forwards would only work if the log were complete from the
    account's first credit, and it is not: these rows begin the day the
    table was created, against balances that already held a value. Every
    writer gets the figure back from the balance repository for free, so
    recording it costs nothing and makes a single row self-contained.

    Attributes
    ----------
    id : `int`
        Autoincrementing primary key, from `HistoryLog`.
    player_id : `int`
        Whose balance moved. Survives that player's deletion and purge.
    type : `PaymentType`
        Why it moved.
    currency : `Currency`
        Which currency moved.
    amount : `int`
        How much, signed — positive credits, negative debits.
    balance : `int`
        The player's balance in that currency after the movement.
    counterparty_id : `int` | `None`
        The other party in the event: the player on the far side of a
        transfer, set on both its rows, or the admin behind an
        adjustment. None for an event the player is alone in.
    reference : `str` | `None`
        What the movement was for, as the ID of whatever caused it — the
        print drawn, the item bought. None where the `type` is the whole
        explanation.
    paid_at : `datetime`
        When the balance moved. Timezone-aware.

    Constraints
    -----------
    `amount != 0` - A movement of nothing is not an event
    """

    __tablename__ = "payment_history"

    # ── Event ─────────────────────────────────────────────────────────────────

    player_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        index=True,
    )

    type: Mapped[PaymentType] = mapped_column(
        StringEnum(PaymentType),
        nullable=False,
        index=True,
    )

    # ── Movement ──────────────────────────────────────────────────────────────

    currency: Mapped[Currency] = mapped_column(
        StringEnum(Currency),
        nullable=False,
        index=True,
    )

    amount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    balance: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # ── Context ───────────────────────────────────────────────────────────────

    counterparty_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
        index=True,
    )

    reference: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    # ── Timestamps ────────────────────────────────────────────────────────────

    paid_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        nullable=False,
        server_default=func.now(),
    )

    # ── Constraints ───────────────────────────────────────────────────────────

    __table_args__ = (
        CheckConstraint(
            "amount != 0",
            name="ck_payment_history_amount_nonzero",
        ),
    )
