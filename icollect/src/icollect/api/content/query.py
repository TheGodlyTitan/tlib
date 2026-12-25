"""
Query
~~~~~
`CardQuery` is a value a caller fills in, not a stage of the pipeline.
It imports neither `sync/` nor `catalog/`, and neither imports it, so
the one direction inside the package is untouched by its presence.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, replace

if TYPE_CHECKING:
    from lib.enums import (
        CardSupertype,
        CardSubtypes,
        CardEnergy,
        CardRarity,
    )
    from lib.types import (
        ExpansionID,
        SeriesID,
        SetID,
    )


__all__ = (
    "CardQuery",
)


@dataclass(frozen=True, slots=True)
class CardQuery:
    """
    A set of card filters, as chosen by a user rather than as SQL.

    Every field is optional. None means "not filtered", never "match
    nothing": an empty query is a legitimate one, and means every card.

    Attributes
    ----------
    name : `str` | `None`
        Card name, matched with case and accents folded and ranked
        exact, then prefix, then substring.
    artist : `str` | `None`
        Illustrator credit, matched exactly.
    rarity : `CardRarity` | `None`
        A single rarity.
    supertype : `CardSupertype` | `None`
        Pokemon, Trainer or Energy.
    energy : `CardEnergy` | `None`
        Energy types, as a bitmask. Matches cards sharing any of them.
    subtypes : `CardSubtypes` | `None`
        Subtypes, as a bitmask. Matches cards sharing any of them.
    pokedex : `int` | `None`
        A Pokedex number the card features.
    secret : `bool` | `None`
        Tri-state: secret rares only, ordinary cards only, or both.
    series_id, expansion_id, set_id
        Restrict to one point in the hierarchy.
    """

    name:         str | None = None
    artist:       str | None = None
    rarity:       CardRarity | None = None
    supertype:    CardSupertype | None = None
    energy:       CardEnergy | None = None
    subtypes:     CardSubtypes | None = None
    pokedex:      int | None = None
    secret:       bool | None = None

    series_id:    SeriesID | None = None
    expansion_id: ExpansionID | None = None
    set_id:       SetID | None = None

    @property
    def is_empty(self) -> bool:
        """Whether no filter at all is set."""
        return not self.as_filters()

    def narrowed(self, **changes) -> CardQuery:
        """Return a copy with fields replaced; None clears a filter."""
        return replace(self, **changes)

    def as_filters(self) -> dict:
        """Render the active filters as keywords for `Catalog.find_cards`."""
        fields = {
            "name":         self.name,
            "artist":       self.artist,
            "rarity":       self.rarity,
            "supertype":    self.supertype,
            "energy":       self.energy,
            "subtypes":     self.subtypes,
            "pokedex":      self.pokedex,
            "is_secret":    self.secret,
            "series_id":    self.series_id,
            "expansion_id": self.expansion_id,
            "set_id":       self.set_id,
        }
        return {
            key: value
            for key, value in fields.items()
            if value is not None
        }

    def describe(self) -> list[str]:
        """
        Render the active filters as display lines, in a stable order.

        Empty when nothing is filtered.
        """
        lines: list[str] = []

        if self.name is not None:
            lines.append(f"Name: `{self.name}`")
        if self.artist is not None:
            lines.append(f"Artist: `{self.artist}`")
        if self.rarity is not None:
            lines.append(f"Rarity: `{self.rarity.label}`")
        if self.supertype is not None:
            lines.append(f"Supertype: `{self.supertype.label}`")
        if self.energy is not None:
            labels = ", ".join(f"`{energy.label}`" for energy in self.energy)
            lines.append(f"Energy: {labels}")
        if self.subtypes is not None:
            labels = ", ".join(f"`{label}`" for label in self.subtypes.labels)
            lines.append(f"Subtype: {labels}")
        if self.pokedex is not None:
            lines.append(f"Pokédex: `#{self.pokedex}`")
        if self.secret is not None:
            lines.append("Secrets: `Only`" if self.secret else "Secrets: `Excluded`")
        if self.series_id is not None:
            lines.append(f"Series: `{self.series_id}`")
        if self.expansion_id is not None:
            lines.append(f"Expansion: `{self.expansion_id}`")
        if self.set_id is not None:
            lines.append(f"Set: `{self.set_id}`")

        return lines

