from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

from api.accounts import AccountStatus

if TYPE_CHECKING:
    from datetime import datetime
    from lib.types import CurrencyAmounts


__all__ = (
    "PlayerProfile",
)


@dataclass(frozen=True, slots=True)
class PlayerProfile:
    """
    One player's standing, as a profile shows it.

    Holds no ban, pity or XP figure: any player may open this page
    against any other, and the level is the only part of progression
    meant to be public.

    An ID with no profile to show (never registered, deleted, banned,
    or hidden by its owner) carries its `status` and every other field
    at its zero value; `is_available` tells the two apart.

    Attributes
    ----------
    registered_at : `datetime` | `None`
        When the account was created, or `None` if it never was.
    level : `int`
        The level their XP resolves to.
    balances : `CurrencyAmounts` | `None`
        Amount held per currency, zero-filled across every member, so
        the mapping is safe to index.
    copies : `int`
        Card copies currently owned.
    distinct_cards : `int`
        How many different cards those copies cover, the numerator of
        collection completion.
    draws : `int`
        Draws ever made. Outlives the account, since the draw log holds
        no foreign key to `players`.
    last_draw_at : `datetime` | `None`
        When they last drew, or `None` if never.
    visitors : `int`
        How many different players opened this profile today, the
        viewer included.
    is_private : `bool`
        Whether the owner has closed their profile to this viewer. An
        active account reads as unavailable while it is True.
    """

    player_id:      int
    status:         AccountStatus
    registered_at:  datetime | None       = None
    level:          int                   = 0
    balances:       CurrencyAmounts | None = None
    copies:         int                   = 0
    distinct_cards: int                   = 0
    draws:          int                   = 0
    last_draw_at:   datetime | None       = None
    visitors:       int                   = 0
    is_private:     bool                  = False

    @property
    def is_available(self) -> bool:
        """Whether this ID has a profile another player may be shown."""
        return self.status is AccountStatus.ACTIVE and not self.is_private
