from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

from lib.enums import (
    CardEnergy,
    CardSubtypes,
)

from ....types import OptionsFilter

if TYPE_CHECKING:
    from typing import Sequence
    from lib.types import SetID
    from lib.enums import (
        CardSupertype,
        CardRarity,
    )
    from api.content import Card


__all__ = (
    "CardCatalogFilter",
)


@dataclass(frozen=True)
class CardCatalogFilter(OptionsFilter["Card"]):
    """
    Active filters for the card catalog.

    Two kinds of field, deliberately typed differently:

    - **Sets of members** for rarity, supertype and set, where the values
      are unrelated alternatives and the filter means "any of these".
    - **Bitmasks** for energy and subtypes, because that is what the card
      itself stores. A dual-type card holds `FIRE | WATER` in one field, so
      testing it against a mask is a single `&` — where a set of members
      would need the card's mask decomposed on every comparison. The v1
      filter declared `set[CardEnergy]` while its modal submitted a
      combined mask, so the two disagreed about the type and the filter
      silently matched nothing.

    Frozen, so the sets are converted to `frozenset` on construction —
    otherwise `is_default` could not compare two filters, and a mutable
    default would leak between pages.

    Attributes
    ----------
    secrets_only : `bool`
        Show only cards numbered beyond the set total.
    rarities : `frozenset[CardRarity]`
        Any-of filter over rarity. Empty means unfiltered.
    supertypes : `frozenset[CardSupertype]`
        Any-of filter over supertype. Empty means unfiltered.
    set_ids : `frozenset[SetID]`
        Any-of filter over the expansion's sets. Empty means unfiltered.
    energy : `CardEnergy`
        Bitmask of energy types. `NONE` means unfiltered.
    subtypes : `CardSubtypes`
        Bitmask of subtypes. `NONE` means unfiltered.
    """

    secrets_only: bool = False

    rarities:   frozenset[CardRarity]    = field(default_factory=frozenset)
    supertypes: frozenset[CardSupertype] = field(default_factory=frozenset)
    set_ids:    frozenset[SetID]         = field(default_factory=frozenset)

    energy:   CardEnergy   = CardEnergy.NONE
    subtypes: CardSubtypes = CardSubtypes.NONE

    def apply(self, rows: Sequence[Card]) -> list[Card]:
        """
        Return the cards this filter admits.

        Parameters
        ----------
        rows : `Sequence[Card]`
            The cards to filter.

        Returns
        -------
        `list[Card]`
            The cards passing every active filter.
        """
        result = list(rows)

        if self.supertypes:
            result = [c for c in result if c.supertype in self.supertypes]
        if self.rarities:
            result = [c for c in result if c.rarity in self.rarities]
        if self.set_ids:
            result = [c for c in result if c.set_id in self.set_ids]
        if self.energy:
            result = [c for c in result if c.energy & self.energy]
        if self.subtypes:
            result = [c for c in result if c.subtypes & self.subtypes]
        if self.secrets_only:
            result = [c for c in result if c.is_secret]

        return result

    @property
    def is_empty(self) -> bool:
        """Whether no filter is active."""
        return not any((
            self.secrets_only,
            self.rarities,
            self.supertypes,
            self.set_ids,
            self.energy,
            self.subtypes,
        ))
