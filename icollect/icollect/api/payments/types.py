from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from lib.enums import Currency


__all__ = (
    "TransferResult",
)


@dataclass(frozen=True, slots=True)
class TransferResult:
    """
    What one completed transfer moved, and where both sides landed.

    Only built once both balance writes have gone in, so every field
    is a fact about the database; a refused transfer raises a
    `PaymentError` and produces none of these.

    Attributes
    ----------
    currency : `Currency`
        The currency that moved.
    amount : `int`
        How much moved, as a positive magnitude. The sender's log row
        holds its negative; see `PaymentHistory`.
    sender_balance : `int`
        The sender's balance in that currency after the debit.
    recipient_balance : `int`
        The recipient's balance in that currency after the credit.
    """

    currency:          Currency
    amount:            int
    sender_balance:    int
    recipient_balance: int
