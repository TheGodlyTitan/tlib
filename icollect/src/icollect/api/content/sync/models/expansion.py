from __future__ import annotations
from typing import ClassVar, Any
from datetime import date

from pydantic import (
    field_validator,
    Field,
)

from lib.enums import (
    ExpansionType,
    ContentScope,
)

from .base import (
    ContentEntity,
    lowercase_slug,
    as_list,
)
from .set import RawSet


__all__ = (
    "RawExpansion",
)


class RawExpansion(ContentEntity):
    """
    A single expansion parsed from YAML.

    Sets live in the same file, nested under `sets`, unlike
    `expansions_dir` and `cards_file`, which point at separate files.
    `series_id` isn't a field — an expansion is only ever reached
    through its parent series during the cascade, never self-declared.

    Sets are parsed separately from the expansion shell. See `split`
    for why.

    Attributes
    ----------
    id : `str`
        The expansion's ID.
    name : `str`
        The expansion's display name.
    code : `str`
        The short printed code, e.g. "BS" for Base Set.
    type : `ExpansionType`
        Whether this is a regular expansion, a promo set, and so on.
    release_date : `date`
        The expansion's release date.
    weight : `float`
        Relative draw weight of the expansion within its series.
    symbol_url : `str` | `None`
        Image of the expansion's set symbol.
    logo_url : `str` | `None`
        Image of the expansion's logo.
    sets : `list[RawSet]`
        The expansion's sets. Left empty when the shell is parsed via
        `split`, with the sets validated individually instead.
    """

    SCOPE: ClassVar[ContentScope] = ContentScope.EXPANSION

    # ── Fields ────────────────────────────────────────────────────────────────

    name:         str
    code:         str
    type:         ExpansionType
    release_date: date
    weight:       float         = Field(ge=0.0)
    symbol_url:   str | None    = None
    logo_url:     str | None    = None
    sets:         list[RawSet]  = Field(default_factory=list)

    # ── Field Validators ──────────────────────────────────────────────────────

    @field_validator("type", mode="before")
    @classmethod
    def normalise_type(cls, value: object) -> object:
        """
        Lowercase an expansion type slug before the enum is built.

        Parameters
        ----------
        value : `object`
            The raw type value.

        Returns
        -------
        `object`
            The cleaned value.
        """
        return lowercase_slug(value)

    @field_validator("sets", mode="before")
    @classmethod
    def coerce_sets(cls, value: object) -> list:
        """
        Treat a null `sets` key the same as an empty list.

        Parameters
        ----------
        value : `object`
            The raw sets value.

        Returns
        -------
        `list`
            The list, empty if the value was null.

        Raises
        ------
        `ValueError`
            If the value is neither null nor a list.
        """
        return as_list(value, "sets")

    # ── Construction ──────────────────────────────────────────────────────────

    @classmethod
    def split(cls, raw: dict[str, Any]) -> tuple[dict[str, Any], list[Any]]:
        """
        Separate an expansion's own fields from its nested set
        entries, without validating either.

        This exists so a malformed set doesn't take its expansion down
        with it. In v1, `sets` was validated as part of the expansion,
        so one bad set failed the whole `RawExpansion` — the expansion
        and every *other* set under it were skipped, and the failure
        was attributed to the `EXPANSION` scope, where the `SET`
        scope's own failure policy could never apply to it.

        The manager validates the shell first, then each set entry on
        its own, so a bad set is skipped as a set and its siblings
        still sync.

        Parameters
        ----------
        raw : `dict[str, Any]`
            The raw expansion entry, straight from YAML.

        Returns
        -------
        `tuple[dict[str, Any], list[Any]]`
            The expansion's fields with `sets` removed, and the raw
            set entries.

        Raises
        ------
        `ValueError`
            If `sets` is present but is neither null nor a list.
        """
        shell = dict(raw)
        sets = as_list(shell.pop("sets", None), "sets")
        return shell, sets
