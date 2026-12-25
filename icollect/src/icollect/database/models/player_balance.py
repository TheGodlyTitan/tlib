from __future__ import annotations
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger, 
    CheckConstraint, 
    ForeignKey, 
    Integer
)
from sqlalchemy.orm import (
    Mapped, 
    mapped_column, 
    relationship
)


from lib.enums import Currency

from .declarative import Base
from .mixins import TimestampMixin
from .columns import StringEnum

if TYPE_CHECKING:
    from .player import Player


class PlayerBalance(
    Base,
    TimestampMixin,
):
    """
    A player's balance for a single currency.

    One row per player per currency. All rows are created during
    onboarding — every player starts with a zero balance for each
    currency. Balances are always non-negative, enforced at the
    DB constraint level.

    Attributes
    ----------
    player_id : `PlayerID`
        The ID of the player this balance belongs to. Composite primary key.
    player : `Player`
        The player this balance belongs to.
    currency : `Currency`
        The currency this balance tracks. Composite primary key.
    balance : `int`
        The current balance. Always >= 0.
    """

    __tablename__ = "player_balances"
    
    # ── Ownership ────────────────────────────────────────────────────────────
    
    player_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("players.id", ondelete="CASCADE"),
        primary_key=True,
    )

    player: Mapped[Player] = relationship(
        "Player",
        back_populates="balances",
    )
    
    # ── Currency ─────────────────────────────────────────────────────────────
    
    currency: Mapped[Currency] = mapped_column(
        StringEnum(Currency),
        primary_key=True,
    )
    
    balance: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )


    # ── Constraints ───────────────────────────────────────────────────────────
    
    __table_args__ = (
        CheckConstraint(
            "balance >= 0",
            name="ck_player_balance_non_negative",
        ),
    )