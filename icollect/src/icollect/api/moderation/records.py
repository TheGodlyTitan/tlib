from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from datetime import datetime
    from lib.types import CurrencyAmounts
    from api.accounts import AccountStatus


__all__ = (
    "PlayerRecord",
)


@dataclass(frozen=True, slots=True)
class PlayerRecord:
    """
    Everything the inspector knows about one Discord ID.

    An ID that never registered still produces a record, with `status`
    NONE and the rest at their zero values.

    Attributes
    ----------
    registered_at : `datetime` | `None`
        `None` if the account was never created.
    deleted_at : `datetime` | `None`
        `None` while the account is active.
    ban_reason : `str` | `None`
        `None` if the ID is not banned, as are `banned_by` and
        `banned_at`.
    balances : `CurrencyAmounts` | `None`
        Held amount per currency, zero-filled for every currency.
        `None` only on a record built without balances.
    draws : `int`
        Draws ever made. Outlives the account — the log has no foreign
        key to `players`, so a purged ID can still show a draw count.
    last_draw_at : `datetime` | `None`
        `None` if they never drew.
    """

    player_id:     int
    status:        AccountStatus
    registered_at: datetime | None = None
    deleted_at:    datetime | None = None
    ban_reason:    str | None      = None
    banned_by:     int | None      = None
    banned_at:     datetime | None = None
    balances:      CurrencyAmounts | None = None
    xp:            int = 0
    level:         int = 0
    pity:          int = 0
    copies:        int = 0
    draws:         int = 0
    last_draw_at:  datetime | None = None

    @property
    def exists(self) -> bool:
        """
        Whether a player row backs this ID.

        Not `status.is_registered` for a banned ID: a ban is recorded
        against the Discord ID with no foreign key to `players`, so
        BANNED says nothing either way about the row.
        """
        return self.registered_at is not None
