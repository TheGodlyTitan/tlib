from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

from api.accounts import AccountStatus

if TYPE_CHECKING:
    from api.content import Print


__all__ = (
    "WishlistSnapshot",
)


@dataclass(frozen=True, slots=True)
class WishlistSnapshot:
    """
    One player's wishlist, as a page shows it.

    An ID with nothing to show carries its status and no prints;
    `is_available` is what a caller reads, and which state it is in
    is not for another player to see.

    Attributes
    ----------
    player_id : `int`
        The Discord ID this describes.
    status : `AccountStatus`
        The account state behind that ID.
    prints : `tuple[Print, ...]`
        The prints wanted, oldest wish first. Empty for an ID with no
        wishlist to show.
    capacity : `int`
        How many prints this player may hold in total.
    """

    player_id: int
    status:    AccountStatus
    prints:    tuple[Print, ...] = ()
    capacity:  int                     = 0

    @property
    def is_available(self) -> bool:
        """Whether this ID has a wishlist another player may be shown."""
        return self.status is AccountStatus.ACTIVE

    @property
    def count(self) -> int:
        """
        How many prints are on the list.

        Below the row count when the catalog cannot name a wished
        print, which is why the cap is counted in the database.
        """
        return len(self.prints)

    @property
    def is_empty(self) -> bool:
        """Whether the player wants nothing."""
        return not self.prints
