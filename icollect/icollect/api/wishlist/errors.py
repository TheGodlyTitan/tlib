from __future__ import annotations


__all__ = (
    "WishlistError",
    "WishlistFullError",
)


class WishlistError(Exception):
    """Base exception for every wishlist error."""


class WishlistFullError(WishlistError):
    """
    A submit would take a player past their slot count.

    Attributes
    ----------
    wanted : `int`
        How many prints the player would hold if this submit landed,
        not the number they ticked: a submit that both adds and
        removes is scored as a whole.
    capacity : `int`
        How many they may hold.
    """

    def __init__(self, wanted: int, capacity: int) -> None:
        self.wanted   = wanted
        self.capacity = capacity

        super().__init__(
            f"Wishlist would hold {wanted} of {capacity} slots.",
        )

    @property
    def overflow(self) -> int:
        """How many prints over the cap the submit went."""
        return self.wanted - self.capacity
