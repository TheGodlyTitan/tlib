from __future__ import annotations
from typing import TYPE_CHECKING
from enum import StrEnum

if TYPE_CHECKING:
    from typing import Mapping


__all__ = (
    "ListingSort",
)


class ListingSort(StrEnum):
    """The order a listing snapshot was taken in.

    Not a `ScrydexEnum`: the API never sends one of these. It is the
    SDK's own vocabulary for a sort order a caller asks for, so an
    unknown value raises rather than being kept as a string.

    Half of a snapshot's primary key, with the card's ID, so the 100
    newest listings of a card are one row and the 50 cheapest another.
    """

    NEWEST   = "newest"
    OLDEST   = "oldest"
    CHEAPEST = "cheapest"
    PRICIEST = "priciest"

    @property
    def order_by(self) -> str:
        """The ``orderBy`` value the API is asked for to get this order.

        The field names are the listing model's own, and the ``-``
        prefix for descending is the convention the documented
        ``orderBy`` examples use.

        Notes
        -----
        Unconfirmed, on the same terms as the listings endpoints
        themselves; ``docs/api-endpoints.md`` records what is still
        open. An ``orderBy`` the API does not understand is ignored
        rather than rejected and the page is served at full cost, so a
        wrong value here is a snapshot that claims an order it does not
        hold.
        """
        return ORDER_BY[self]


ORDER_BY: Mapping[ListingSort, str] = {
    ListingSort.NEWEST:   "-sold_at",
    ListingSort.OLDEST:   "sold_at",
    ListingSort.CHEAPEST: "price",
    ListingSort.PRICIEST: "-price",
}
"""Each sort order, to the ``orderBy`` that asks the API for it."""
