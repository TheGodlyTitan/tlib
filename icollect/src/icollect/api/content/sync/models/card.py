from __future__ import annotations
from typing import ClassVar
from collections import Counter

from pydantic import (
    field_validator,
    model_validator,
    Field,
)

from lib.enums import (
    CardSupertype,
    CardSubtypes,
    ContentScope,
    CardEnergy,
    CardRarity,
)

from .base import (
    ContentEntity,
    lowercase_slug,
    as_list,
)
from .print import RawPrint


__all__ = (
    "RawCard",
)


class RawCard(ContentEntity):
    """
    A single card parsed from YAML, along with its prints.

    Changes from v1:

    - `is_secret` is declared. The column exists on the `cards`
      table, 47 cards in the data set it, and v1 didn't have the
      field — so every one of them synced as `is_secret=False`.
    - `number` is derived here, as a validated property, instead of
      by a manager helper that did `card_id.rsplit("-", 1)[1]` and
      raised `IndexError` on any ID without a hyphen.
    - `supertype` goes through `CardSupertype.parse`, which folds the
      accent in "Pokémon"; v1's plain lowercase would reject it.
    - Duplicate print variants are rejected. v1 keyed prints by
      variant when resolving IDs, so two prints sharing a variant
      quietly collapsed onto one row.
    - Validators report every offending value rather than the first.

    Attributes
    ----------
    id : `str`
        The card's ID, of the form `<set-code>-<number>`.
    name : `str`
        The card's printed name.
    supertype : `CardSupertype`
        Pokémon, Trainer, or Energy.
    subtypes : `CardSubtypes`
        Combined subtype bitmask.
    energy : `CardEnergy`
        Combined energy-type bitmask.
    pokedex : `list[int]`
        Pokédex numbers depicted on the card.
    rarity : `CardRarity`
        The card's rarity, which must appear in its set's rarity
        table.
    weight : `float`
        Relative draw weight within its rarity tier.
    is_secret : `bool`
        Whether the card is a secret rare — numbered beyond its set's
        printed total.
    artist : `str` | `None`
        Illustrator credit.
    image_url : `str` | `None`
        Default image for the card.
    prints : `list[RawPrint]`
        Every printing of this card. A primary print is synthesised
        if the YAML doesn't list one.
    """

    SCOPE: ClassVar[ContentScope] = ContentScope.CARD

    # ── Fields ────────────────────────────────────────────────────────────────

    name:      str
    supertype: CardSupertype
    subtypes:  CardSubtypes    = CardSubtypes.NONE
    energy:    CardEnergy      = CardEnergy.NONE
    pokedex:   list[int]       = Field(default_factory=list)
    rarity:    CardRarity
    weight:    float           = Field(ge=0.0)
    is_secret: bool            = False
    artist:    str | None      = None
    image_url: str | None      = None
    prints:    list[RawPrint]  = Field(default_factory=list)

    # ── Field Validators ──────────────────────────────────────────────────────

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        """
        Require an ID of the form `<set-code>-<number>`.

        The number half is the card's printed number, split out by
        `number` below, so an ID without it can't be synced.

        Parameters
        ----------
        value : `str`
            The raw card ID.

        Returns
        -------
        `str`
            The value unchanged.

        Raises
        ------
        `ValueError`
            If the ID has no `-`, or either half is empty.
        """
        prefix, separator, number = value.rpartition("-")
        if not separator or not prefix or not number:
            raise ValueError(
                f"card id must be of the form '<set-code>-<number>', "
                f"got {value!r}"
            )
        return value

    @field_validator("rarity", mode="before")
    @classmethod
    def normalise_rarity(cls, value: object) -> object:
        """
        Lowercase a rarity slug before the enum is constructed.

        Parameters
        ----------
        value : `object`
            The raw rarity value.

        Returns
        -------
        `object`
            The cleaned value.
        """
        return lowercase_slug(value)

    @field_validator("supertype", mode="before")
    @classmethod
    def validate_supertype(cls, value: object) -> object:
        """
        Parse a supertype, normalising case and the accent in
        "Pokémon".

        Parameters
        ----------
        value : `object`
            The raw supertype value.

        Returns
        -------
        `object`
            The parsed `CardSupertype`, or the value unchanged if it
            wasn't a string for `parse` to handle.

        Raises
        ------
        `ValueError`
            If the value doesn't name a supertype.
        """
        if isinstance(value, str):
            return CardSupertype.parse(value.strip())
        return value

    @field_validator("subtypes", mode="before")
    @classmethod
    def validate_subtypes(cls, value: object) -> CardSubtypes:
        """
        Coerce a list of subtype labels into a combined bitmask.

        Parameters
        ----------
        value : `object`
            A list of subtype display labels, or None.

        Returns
        -------
        `CardSubtypes`
            The combined bitmask.

        Raises
        ------
        `ValueError`
            If the value isn't a list, or names an unknown subtype.
        """
        if isinstance(value, CardSubtypes):
            return value
        return CardSubtypes.parse(as_list(value, "subtypes"))

    @field_validator("energy", mode="before")
    @classmethod
    def validate_energy(cls, value: object) -> CardEnergy:
        """
        Coerce a list of energy labels into a combined bitmask.

        Parameters
        ----------
        value : `object`
            A list of energy type labels, or None.

        Returns
        -------
        `CardEnergy`
            The combined bitmask.

        Raises
        ------
        `ValueError`
            If the value isn't a list, or names an unknown energy
            type.
        """
        if isinstance(value, CardEnergy):
            return value
        return CardEnergy.parse(as_list(value, "energy"))

    @field_validator("pokedex", mode="before")
    @classmethod
    def coerce_pokedex(cls, value: object) -> list:
        """
        Treat a null `pokedex` as an empty list.

        Parameters
        ----------
        value : `object`
            The raw pokedex value.

        Returns
        -------
        `list`
            The list, empty if the value was null.

        Raises
        ------
        `ValueError`
            If the value is neither null nor a list.
        """
        return as_list(value, "pokedex")

    @field_validator("pokedex")
    @classmethod
    def validate_pokedex(cls, value: list[int]) -> list[int]:
        """
        Reject non-positive or duplicated Pokédex numbers.

        The lower bound matches the `number >= 1` check constraint on
        the `card_pokedex` table; the duplicate check matches its
        composite primary key, which v1 left to fail as an integrity
        error at flush time.

        Parameters
        ----------
        value : `list[int]`
            The parsed Pokédex numbers.

        Returns
        -------
        `list[int]`
            The value unchanged.

        Raises
        ------
        `ValueError`
            If any number is below 1, or appears more than once.
        """
        invalid = [n for n in value if n < 1]
        if invalid:
            raise ValueError(
                f"pokedex numbers must be >= 1, got {sorted(invalid)}"
            )

        repeated = sorted(n for n, count in Counter(value).items() if count > 1)
        if repeated:
            raise ValueError(f"duplicate pokedex number(s): {repeated}")

        return value

    # ── Model Validators ──────────────────────────────────────────────────────

    @model_validator(mode="after")
    def validate_trainer_has_no_energy(self) -> RawCard:
        """
        A Trainer card can't carry an energy type — energy applies to
        Pokémon and Energy cards only.

        Returns
        -------
        `RawCard`
            This instance, unchanged.

        Raises
        ------
        `ValueError`
            If a Trainer card declares an energy type.
        """
        if self.supertype is CardSupertype.TRAINER and self.energy is not CardEnergy.NONE:
            raise ValueError(
                f"card {self.id!r} is a Trainer but declares energy "
                f"{self.energy!r} — Trainers can't have an energy type"
            )
        return self

    @model_validator(mode="after")
    def validate_prints(self) -> RawCard:
        """
        Check the print list as a whole, before chances are resolved.

        Three rules, each reported against every offender rather than
        the first:

        - At most one primary print (`variant: null`).
        - No two prints sharing a variant name.
        - Every variant states a `chance`.

        Returns
        -------
        `RawCard`
            This instance, unchanged.

        Raises
        ------
        `ValueError`
            If any of the three rules is broken.
        """
        primaries = [p for p in self.prints if p.is_primary]
        if len(primaries) > 1:
            raise ValueError(
                f"card {self.id!r} declares {len(primaries)} prints with "
                f"variant=null — only one primary print is allowed"
            )

        variants = [p.variant for p in self.prints if not p.is_primary]
        repeated = sorted(v for v, count in Counter(variants).items() if count > 1)
        if repeated:
            raise ValueError(
                f"card {self.id!r} declares duplicate print variant(s): "
                f"{repeated}"
            )

        missing = [p.variant for p in self.prints if not p.is_primary and p.chance is None]
        if missing:
            raise ValueError(
                f"card {self.id!r} has print variant(s) with no chance: "
                f"{sorted(missing)} — only the primary print may omit it"
            )

        return self

    @model_validator(mode="after")
    def validate_primary_print(self) -> RawCard:
        """
        Reject a primary print entry that carries no information.

        The primary print is synthesised automatically, so a bare
        `variant: null` entry with neither flags, an image, nor an
        explicit chance is redundant and most likely a YAML slip.

        Returns
        -------
        `RawCard`
            This instance, unchanged.

        Raises
        ------
        `ValueError`
            If a listed primary print carries nothing.
        """
        for entry in self.prints:
            if not entry.is_primary:
                continue
            carries = entry.flags or entry.image_url or entry.chance is not None
            if not carries:
                raise ValueError(
                    f"card {self.id!r} lists a primary print that carries "
                    f"no flags, image, or chance — it is synthesised "
                    f"automatically, so the entry can be removed"
                )
        return self

    @model_validator(mode="after")
    def resolve_primary_chance(self) -> RawCard:
        """
        Resolve the primary print's chance as whatever remains of 100
        once every variant has taken its share, synthesising the
        primary print if the YAML doesn't list one.

        An explicitly stated primary chance is honoured rather than
        overwritten — v1 assigned the remainder unconditionally, so a
        stated value was silently discarded.

        Returns
        -------
        `RawCard`
            This instance, with the primary print present and its
            chance set.

        Raises
        ------
        `ValueError`
            If the variants already consume 100 or more, leaving the
            primary print undrawable, or if a stated primary chance
            doesn't square with the variants.
        """
        variant_total = sum(p.chance or 0.0 for p in self.prints if not p.is_primary)
        remainder = round(100.0 - variant_total, 4)

        primary = next((p for p in self.prints if p.is_primary), None)

        if primary is not None and primary.chance is not None:
            if round(primary.chance + variant_total, 2) != 100.0:
                raise ValueError(
                    f"card {self.id!r} print chances sum to "
                    f"{round(primary.chance + variant_total, 4)} — expected 100"
                )
            return self

        if remainder <= 0:
            raise ValueError(
                f"card {self.id!r} variant chances already sum to "
                f"{variant_total} — no room left for the primary print"
            )

        if primary is None:
            self.prints.append(RawPrint(variant=None, chance=remainder))
        else:
            primary.chance = remainder

        return self

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def number(self) -> str:
        """
        The card's printed number, taken from the tail of its ID.

        Returns
        -------
        `str`
            The portion of the ID after the final `-`.
        """
        return self.id.rpartition("-")[2]

    @property
    def primary_print(self) -> RawPrint:
        """
        The card's primary print, which always exists after
        validation.

        Returns
        -------
        `RawPrint`
            The print with `variant` of None.
        """
        return next(p for p in self.prints if p.is_primary)
