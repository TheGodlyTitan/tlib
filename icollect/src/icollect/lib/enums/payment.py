from __future__ import annotations

from enum import (
    StrEnum,
    auto,
)


__all__ = (
    "PaymentType",
)


class PaymentType(StrEnum):
    """
    Identifies why currency moved into or out of a player's balance.

    Values are stored as lowercase slugs in the database.

    One member per reason, never per direction
    ------------------------------------------
    Direction lives in the sign of `PaymentHistory.amount`, so a
    transfer is two rows both typed `TRANSFER` — the sender's negative
    and the recipient's positive — and "every transfer this player
    made" stays one filter instead of two. Spelling the direction into
    the member would double every reason that can go both ways, which
    `ADMIN_ADJUSTMENT` already does and a refund would do next.

    Members
    -------
    `DRAW_REWARD`        - Paid out by a draw.
    `ACHIEVEMENT_REWARD` - Paid out by earning an achievement.
    `DAILY_REWARD`       - Paid out by a daily claim.
    `CARD_DISCARD`       - Paid out for throwing a drawn card away.
    `REGISTRATION`       - Granted as a starting balance at onboarding.
    `TRANSFER`           - Moved between two players by `/pay`.
    `PURCHASE`           - Spent buying something from the bot.
    `ADMIN_ADJUSTMENT`   - Written by an admin, up or down.
    """

    DRAW_REWARD        = auto()
    ACHIEVEMENT_REWARD = auto()
    DAILY_REWARD       = auto()
    CARD_DISCARD       = auto()
    REGISTRATION       = auto()
    TRANSFER           = auto()
    PURCHASE           = auto()
    ADMIN_ADJUSTMENT   = auto()
