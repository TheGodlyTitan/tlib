from __future__ import annotations
from typing import ClassVar

from pydantic import (
    field_validator,
    model_validator,
    Field,
)

from lib.types import RarityChances
from lib.enums import (
    ContentScope,
    CardRarity,
)

from .base import (
    ContentEntity,
    relative_path,
)


__all__ = (
    "RawSet",
)


class RawSet(ContentEntity):
    """
    A single set parsed from YAML, nested inside its parent
    expansion's entry.

    `cards_file` names the YAML file holding this set's cards,
    relative to the parent series' `expansions_dir`. It is validated
    here as a safe relative path; the loader resolves it and reports
    a missing file as a source error. Null means the set has no card
    data authored yet, and the sync writes the set row alone.

    Attributes
    ----------
    id : `str`
        The set's ID.
    name : `str`
        The set's display name.
    printed_total : `int`
        The number of cards on the set's printed checklist, excluding
        secret rares.
    weight : `float`
        Relative draw weight of the set within its expansion.
    is_subset : `bool`
        Whether this is a subset of another set rather than a
        standalone one.
    cards_file : `str` | `None`
        Name of the YAML file holding this set's cards, or `None`
        when none has been authored.
    rarities : `RarityChances`
        Draw chance per rarity, summing to 100 — or empty, for a set
        that isn't drawable.
    """

    SCOPE: ClassVar[ContentScope] = ContentScope.SET

    # ── Fields ────────────────────────────────────────────────────────────────

    name:          str
    printed_total: int           = Field(ge=0)
    weight:        float         = Field(ge=0.0)
    is_subset:     bool          = False
    cards_file:    str | None    = None
    rarities:      RarityChances = Field(default_factory=dict)

    # ── Field Validators ──────────────────────────────────────────────────────

    @field_validator("cards_file")
    @classmethod
    def validate_cards_file(cls, value: str | None) -> str | None:
        """
        Validate `cards_file` as a safe path relative to the series'
        expansions directory, letting null through untouched.

        Parameters
        ----------
        value : `str` | `None`
            The raw file name.

        Returns
        -------
        `str` | `None`
            The cleaned relative path, or `None` if the set has no
            card data.

        Raises
        ------
        `ValueError`
            If the value is blank, absolute, or climbs out with `..`.
        """
        if value is None:
            return None
        return relative_path(value, "cards_file")

    @field_validator("rarities", mode="before")
    @classmethod
    def validate_rarities(cls, value: object) -> object:
        """
        Coerce a `{rarity: chance}` mapping into one keyed by
        `CardRarity`.

        Every problem in the table is reported together, so fixing a
        set's rarities takes one sync run rather than one per mistake.

        Parameters
        ----------
        value : `object`
            The raw rarities value — a mapping of rarity name to
            chance, or null.

        Returns
        -------
        `object`
            A `RarityChances` mapping, or the value unchanged if it
            wasn't a mapping for this validator to convert.

        Raises
        ------
        `ValueError`
            If any key names an unknown rarity, or any chance isn't a
            number between 0 and 100.
        """
        if value is None:
            return {}
        if not isinstance(value, dict):
            return value

        mapping: RarityChances = {}
        problems: list[str] = []

        for name, chance in value.items():
            try:
                rarity = name if isinstance(name, CardRarity) else CardRarity(name)
            except ValueError:
                problems.append(f"unknown rarity: {name!r}")
                continue

            if not isinstance(chance, (int, float)) or isinstance(chance, bool):
                problems.append(
                    f"{rarity.value!r} chance must be a number, got {chance!r}"
                )
                continue

            if not 0.0 <= chance <= 100.0:
                problems.append(
                    f"{rarity.value!r} chance must be between 0 and 100, "
                    f"got {chance}"
                )
                continue

            mapping[rarity] = float(chance)

        if problems:
            raise ValueError("invalid rarities — " + "; ".join(problems))

        return mapping

    # ── Model Validators ──────────────────────────────────────────────────────

    @model_validator(mode="after")
    def validate_rarity_total(self) -> RawSet:
        """
        Rarity chances must sum to 100, or the table must be empty.

        An empty table means the set isn't drawable; anything between
        the two is a table someone forgot to finish.

        Returns
        -------
        `RawSet`
            This instance, unchanged.

        Raises
        ------
        `ValueError`
            If the chances sum to anything other than 0 or 100.
        """
        total = round(sum(self.rarities.values()), 2)
        if total not in (0.0, 100.0):
            raise ValueError(
                f"set {self.id!r} rarity chances sum to {total} — expected "
                f"100, or 0 for a set with no rarity table"
            )
        return self

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def is_drawable(self) -> bool:
        """
        Whether this set defines a rarity table and can be drawn from.

        Returns
        -------
        `bool`
            True if the set has at least one rarity.
        """
        return bool(self.rarities)

    @property
    def defined_rarities(self) -> frozenset[CardRarity]:
        """
        The rarities this set defines, for checking its cards against.

        Returns
        -------
        `frozenset[CardRarity]`
            The keys of the rarity table.
        """
        return frozenset(self.rarities)
