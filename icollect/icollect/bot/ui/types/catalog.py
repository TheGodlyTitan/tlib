from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from enum import StrEnum
from abc import (
    abstractmethod,
    ABC,
)

if TYPE_CHECKING:
    from typing import Sequence


__all__ = (
    "OptionsFilter",
    "OptionsOrder",
    "CatalogOptions",
)


# Each order's icon key in `ui.yml`, keyed by member name. The icon does
# not live on the member because a `StrEnum` member's value is already
# the modal's label, and the member names repeat across pages — every
# catalog orders by name, and the binder's table orders by three of the
# same keys — so one table covers every page that orders rows.
_ORDER_ICONS = {
    "NAME_ASC":             "arrow_down_a_z",
    "NAME_DESC":            "arrow_down_z_a",
    "RELEASE_DATE_ASC":     "calander_arrow_up",
    "RELEASE_DATE_DESC":    "calander_arrow_down",
    "NUMBER_ASC":           "arrow_down_0_1",
    "NUMBER_DESC":          "arrow_down_1_0",
    "CARD_COUNT_ASC":       "arrow_down_0_1",
    "CARD_COUNT_DESC":      "arrow_down_1_0",
    "EXPANSION_COUNT_ASC":  "arrow_down_0_1",
    "EXPANSION_COUNT_DESC": "arrow_down_1_0",
    "RARITY_ASC":           "arrow_down_0_1",
    "RARITY_DESC":          "arrow_down_1_0",
    "OBTAINED_ASC":         "calander_arrow_up",
    "OBTAINED_DESC":        "calander_arrow_down",
    "GRADE_DESC":           "arrow_down_1_0",
}


@dataclass(frozen=True)
class OptionsFilter[T](ABC):
    """
    A page's active filter state.

    Frozen: options are replaced rather than mutated. A view holds the
    current options per page and swaps in a new object when the modal
    submits, so nothing can change a filter set that a half-rendered page
    is still reading from.

    Subclasses declare their own fields and implement `apply`.
    """

    @abstractmethod
    def apply(self, rows: Sequence[T]) -> list[T]:
        """
        Return the rows this filter admits.

        Parameters
        ----------
        rows : `Sequence[T]`
            The rows to filter.

        Returns
        -------
        `list[T]`
            The subset passing every active filter.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def is_empty(self) -> bool:
        """Whether no filter is active."""
        raise NotImplementedError


class OptionsOrder(StrEnum):
    """
    A page's sort order.

    A `StrEnum` because the member value is the label shown in the modal's
    radio group and the string that comes back on submit — one value doing
    both jobs means no lookup table to keep in step.

    Subclasses define their own members and implement `apply`.
    """

    def apply[T](self, rows: Sequence[T]) -> list[T]:
        """
        Return the rows in this order.

        Parameters
        ----------
        rows : `Sequence[T]`
            The rows to sort.

        Returns
        -------
        `list[T]`
            A new sorted list. Never sorts in place, since the caller
            may be holding a tuple that belongs to the catalog.
        """
        raise NotImplementedError

    @property
    def icon(self) -> str:
        """
        The `ui.yml` key for this order's icon.

        Every member of every subclass has an entry in `_ORDER_ICONS`,
        which `tests/bot/cogs/catalog/test_order_icons.py`
        holds to.
        """
        return _ORDER_ICONS[self.name]


@dataclass(frozen=True)
class CatalogOptions[T](ABC):
    """
    A page's filter and order state, together.

    Filters narrow, then order sorts — stated once here so no page can do
    it in the other order. `is_default` is what the reset button keys off:
    a page only offers to reset when there is something to reset to.

    Attributes
    ----------
    filters : `OptionsFilter[T]`
        The active filter set.
    order : `OptionsOrder`
        The active sort order.
    """

    filters: OptionsFilter[T]
    order:   OptionsOrder

    def apply(self, rows: Sequence[T]) -> list[T]:
        """
        Filter and sort rows for display.

        Parameters
        ----------
        rows : `Sequence[T]`
            The full row set for the page.

        Returns
        -------
        `list[T]`
            The filtered, ordered rows.
        """
        return self.order.apply(self.filters.apply(rows))

    @property
    def is_empty(self) -> bool:
        """Whether no filter is active."""
        return self.filters.is_empty

    @property
    def is_default(self) -> bool:
        """Whether these options are this page's defaults, untouched."""
        return self == type(self).default()

    @classmethod
    def default(cls) -> CatalogOptions[T]:
        """
        Return this page's default options.

        Every subclass gives each field a default, so the no-argument
        constructor *is* the default state — there is nothing for a
        subclass to override, and no second place for the defaults to live.
        """
        return cls()
