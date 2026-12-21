from __future__ import annotations
from typing import TYPE_CHECKING

from discord import SelectOption

from lib.enums import (
    CardSupertype,
    CardSubtypes,
    CardEnergy,
)

if TYPE_CHECKING:
    from typing import (
        Collection,
        Container,
        Sequence,
    )
    from bot.icons import IconRegistry
    from lib.enums import (
        CardRarity,
        Currency,
    )


__all__ = (
    "supertype_options",
    "currency_options",
    "subtype_options",
    "energy_options",
    "rarity_options",
)


# Two shapes live here, and which one a builder takes says where its
# order comes from. A builder over a closed set the player should always
# read in the same sequence iterates its enum and narrows with `among`;
# one whose order is a decision the caller makes takes its members as a
# `Sequence` and offers them exactly as given.


# ── Currencies ────────────────────────────────────────────────────────────────

def currency_options(
    icons:      IconRegistry,
    currencies: Sequence[Currency],
    default:    Currency | None = None,
) -> list[SelectOption]:
    """
    Build one option per currency, each carrying its emoji.

    Which currencies are offered is the caller's decision and differs
    between the two selects that use this: an admin adjusting a balance
    may touch any of them, a player sending a payment only the
    transferable ones.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves each currency's emoji.
    currencies : `Sequence[Currency]`
        The currencies to offer, in the order they should read.
    default : `Currency` | `None`
        The one the select opens on. `None` opens on none of them,
        which is what a control with no sensible default wants.

    Returns
    -------
    `list[SelectOption]`
        The options, in the order given.
    """
    return [
        SelectOption(
            label   = currency.label,
            value   = currency.value,
            emoji   = icons.get_currency(currency),
            default = currency is default,
        )
        for currency in currencies
    ]


# ── Cards ─────────────────────────────────────────────────────────────────────

def supertype_options(
    icons:  IconRegistry,
    active: Collection[CardSupertype]       = (),
    among:  Container[CardSupertype] | None = None,
) -> list[SelectOption]:
    """
    Build one option per supertype, each carrying its icon.

    Supertypes read in declaration order, which is the order a card
    list is thought about: the Pokémon first, then what supports them.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves each supertype's icon.
    active : `Collection[CardSupertype]`
        The supertypes already in effect, each of which opens ticked. A
        single-select caller passes a one-member collection.
    among : `Container[CardSupertype]` | `None`
        Narrows the offer to the supertypes this holds, so a control
        filtering one page cannot offer a supertype that page has none
        of. `None` offers all three.

    Returns
    -------
    `list[SelectOption]`
        The options, or an empty list when `among` held no supertype.
        Discord refuses a select with no options, so a caller passing
        `among` has to drop or disable the control on an empty list.
    """
    return [
        SelectOption(
            label   = supertype.label,
            value   = supertype.name,
            emoji   = icons.get_supertype(supertype),
            default = supertype in active,
        )
        for supertype in CardSupertype
        if among is None or supertype in among
    ]


def subtype_options(
    active: CardSubtypes                   = CardSubtypes.NONE,
    among:  Container[CardSubtypes] | None = None,
) -> list[SelectOption]:
    """
    Build one option per subtype, in the order the game added them.

    Takes no `IconRegistry`: `icollect.bot.icons` carries no getter for
    a subtype, so there is no emoji to attach and a parameter for one
    would go unread.

    The enum holds more subtypes than a select may carry, so `among` is
    what makes this usable rather than an optional narrowing. Trimming
    to `MAX_SELECT_OPTIONS` is still the caller's, the same as it is
    for every other builder here.

    Parameters
    ----------
    active : `CardSubtypes`
        The mask already in effect. Every subtype it names opens
        ticked.
    among : `Container[CardSubtypes]` | `None`
        Narrows the offer to the subtypes this holds. `None` offers
        every subtype, which is more than one select can show.

    Returns
    -------
    `list[SelectOption]`
        The options, or an empty list when `among` held no subtype.
    """
    return [
        SelectOption(
            label   = subtype.label,
            value   = subtype.name,
            default = bool(active & subtype),
        )
        for subtype in CardSubtypes
        if among is None or subtype in among
    ]


def energy_options(
    icons:  IconRegistry,
    active: CardEnergy                   = CardEnergy.NONE,
    among:  Container[CardEnergy] | None = None,
) -> list[SelectOption]:
    """
    Build one option per energy type, each carrying its emoji.

    Types read in declaration order, which is the order the game prints
    them in. Iterating the enum rather than whatever `among` holds is
    what guarantees it: a set of types gathered off a page of cards has
    no order of its own, and sorting it by name would put Colorless
    between Water and Darkness.

    `CardEnergy.NONE` is the empty mask rather than a type a card
    carries, and a `Flag` class does not yield it, so it is never
    offered and needs no guard here.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves each type's emoji.
    active : `CardEnergy`
        The mask already in effect. Every type it names opens ticked.
    among : `Container[CardEnergy]` | `None`
        Narrows the offer to the types this holds — the ones the cards
        on screen actually carry, so the filter cannot be set to
        something that matches nothing. `None` offers every type, which
        is what a control that filters the whole catalog wants.

    Returns
    -------
    `list[SelectOption]`
        The options, or an empty list when `among` held no type at all.
        Discord refuses a select with no options, so a caller passing
        `among` has to drop or disable the control on an empty list.
    """
    return [
        SelectOption(
            label   = energy.label,
            value   = energy.name,
            emoji   = icons.get_energy(energy),
            default = bool(active & energy),
        )
        for energy in CardEnergy
        if among is None or energy in among
    ]


def rarity_options(
    icons:    IconRegistry,
    rarities: Sequence[CardRarity],
    active:   Collection[CardRarity] = (),
) -> list[SelectOption]:
    """
    Build one option per rarity, each carrying its emoji.

    Takes its rarities in the order they should read rather than
    iterating the enum, because that order is the caller's: the card
    catalog sorts by the pull chance the expansion's sets configure, so
    the list reads the way a pull-rate table does, and no two
    expansions need agree on it.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves each rarity's emoji. `get_rarity` repeats the emoji by
        the rarity's configured count, so the string is not always one
        character.
    rarities : `Sequence[CardRarity]`
        The rarities to offer, in the order they should read.
    active : `Collection[CardRarity]`
        The rarities already in effect, each of which opens ticked.

    Returns
    -------
    `list[SelectOption]`
        The options, in the order given.
    """
    return [
        SelectOption(
            label   = rarity.label,
            value   = rarity.value,
            emoji   = icons.get_rarity(rarity),
            default = rarity in active,
        )
        for rarity in rarities
    ]
