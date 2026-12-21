from __future__ import annotations
from typing import ClassVar
from datetime import date

from pydantic import (
    field_validator,
    Field,
)

from lib.enums import (
    SeriesCategory,
    ContentScope,
)

from .base import (
    ContentEntity,
    lowercase_slug,
    relative_path,
)


__all__ = (
    "RawSeries",
)


class RawSeries(ContentEntity):
    """
    A single series parsed from the top-level `series.yml`.

    `expansions_dir` names the directory holding this series'
    `expansions.yml` and `cards/` folder, relative to the content
    root. It is validated here as a safe relative path; the loader
    resolves it and reports a missing directory as a source error.
    Null means the series has no expansion data authored yet, and
    the sync writes the series row alone.

    Attributes
    ----------
    id : `str`
        The series' ID.
    name : `str`
        The series' display name.
    category : `SeriesCategory`
        Official, pocket, or custom.
    release_date : `date`
        The series' release date.
    weight : `float`
        Relative draw weight of the series.
    image_url : `str` | `None`
        Series logo.
    expansions_dir : `str` | `None`
        Directory holding this series' expansions, relative to the
        content root, or `None` when none has been authored.
    """

    SCOPE: ClassVar[ContentScope] = ContentScope.SERIES

    # ── Fields ────────────────────────────────────────────────────────────────

    name:           str
    category:       SeriesCategory
    release_date:   date
    weight:         float      = Field(ge=0.0)
    image_url:      str | None = None
    expansions_dir: str | None = None

    # ── Field Validators ──────────────────────────────────────────────────────

    @field_validator("category", mode="before")
    @classmethod
    def normalise_category(cls, value: object) -> object:
        """
        Lowercase a category slug before the enum is built.

        Parameters
        ----------
        value : `object`
            The raw category value.

        Returns
        -------
        `object`
            The cleaned value.
        """
        return lowercase_slug(value)

    @field_validator("expansions_dir")
    @classmethod
    def validate_expansions_dir(cls, value: str | None) -> str | None:
        """
        Validate `expansions_dir` as a safe path relative to the
        content root, letting null through untouched.

        Parameters
        ----------
        value : `str` | `None`
            The raw directory value.

        Returns
        -------
        `str` | `None`
            The cleaned relative path, without a trailing separator,
            or `None` if the series has no expansion data.

        Raises
        ------
        `ValueError`
            If the value is blank, absolute, or climbs out with `..`.
        """
        if value is None:
            return None
        return relative_path(value, "expansions_dir")
