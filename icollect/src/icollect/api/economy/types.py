from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from datetime import datetime
    from lib.types import PlayerID
    from lib.enums import (
        PaymentType,
        Currency,
    )


__all__ = (
    "TransactionEntry",
)


@dataclass(frozen=True, slots=True)
class TransactionEntry:
    """
    One `payment_history` row, built the moment a balance moved.

    Field names are that table's column names, so a flush splats an
    entry straight into the row it becomes. One entry is one player: a
    transfer between two players is two entries naming each other as
    counterparty, never one row with two sides.

    Attributes
    ----------
    amount : `int`
        How much, signed. Positive credits and negative debits; never
        zero, which `payment_history` rejects outright.
    balance : `int`
        That player's balance in the currency after the movement.
    counterparty_id : `PlayerID` | `None`
        The other party, where there is one: the player on the far side
        of a transfer, or the admin behind an adjustment. `None` for a
        movement between a player and the system.
    reference : `str` | `None`
        What the movement was for, as the ID of whatever caused it.
    paid_at : `datetime`
        When the balance moved. Captured here because the column's
        server default would stamp the flush instead.
    """

    player_id:       PlayerID
    type:            PaymentType
    currency:        Currency
    amount:          int
    balance:         int
    counterparty_id: PlayerID | None
    reference:       str | None
    paid_at:         datetime
