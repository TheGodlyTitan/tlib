from __future__ import annotations
from typing import TYPE_CHECKING

from discord import SelectOption

from .generics import RowSelect

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from api.content import Print


__all__ = (
    "WishEntrySelect",
    "wish_option",
)


def wish_option(
    icons:  IconRegistry,
    print_: Print,
    /,
) -> SelectOption:
    """
    Render one wished print as an option, labelled so two prints of a
    card read apart.

    `Print.name` carries the variant, and the collector number
    and expansion go in the description rather than the label to keep
    the label inside Discord's length budget. The expansion is there
    because a wishlist mixes sets, so a number on its own does not say
    which `#1` this is.

    A function rather than only a method, because `EditWishesModal`
    offers the same wishes for removal through a checkbox group rather
    than a select: a wish is picked from two controls and has to read
    the same in both.

    Parameters
    ----------
    icons : `IconRegistry`
        For the per-card type icon.
    print_ : `Print`
        The wished print.

    Returns
    -------
    `SelectOption`
        Its option.
    """
    return SelectOption(
        label       = print_.name[:100],
        value       = print_.id,
        description = f"#{print_.card.number} • {print_.expansion.name}"[:100],
        emoji       = icons.get_card(
            print_.card.supertype,
            print_.card.energy,
            print_.card.subtypes,
        ),
    )


class WishEntrySelect(RowSelect["Print"]):
    """
    Picks a wish to open, from the ones on the page.

    One option per wished print rather than per card, because a wish
    is a print and a player wanting two prints of one card has to be
    able to tell them apart.

    Single-select: picking one opens its card, where the print picker
    is what adds and drops wishes. The page itself therefore holds no
    selection to carry across a re-render.

    The option list cannot exceed Discord's limit as long as the cap
    does not: `ICollectConfig` bounds `api.wishlist.max_entries` at the
    same number `RowSelect` clamps to.
    """

    PLACEHOLDER = "View Card"

    def _option(self, row: Print, /) -> SelectOption:
        return wish_option(self._icons, row)
