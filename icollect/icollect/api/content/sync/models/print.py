from __future__ import annotations

from pydantic import field_validator

from lib.enums import PrintFlags

from .base import (
    ContentModel,
    as_list,
)


__all__ = (
    "RawPrint",
)


class RawPrint(ContentModel):
    """
    A single print parsed from YAML.

    A `variant` of None identifies the primary print — the plain,
    unqualified printing of a card. Exactly one primary print exists
    per card; `RawCard` synthesises one if the YAML doesn't list it.

    `chance` is optional on the primary print only, where it resolves
    to whatever is left of 100 once every variant has taken its
    share. On a variant it is required — v1 defaulted a missing
    variant chance to 0 inside a `sum(p.chance or 0 ...)`, so a
    forgotten `chance:` silently produced an undrawable print instead
    of an error.

    Attributes
    ----------
    variant : `str` | `None`
        The variant name, or None for the primary print.
    chance : `float` | `None`
        Draw chance out of 100. None only on the primary print,
        pending resolution by `RawCard`.
    image_url : `str` | `None`
        Image override for this specific printing.
    flags : `PrintFlags`
        Behaviour flags for this printing.
    """

    # ── Fields ────────────────────────────────────────────────────────────────

    variant:   str | None   = None
    chance:    float | None = None
    image_url: str | None   = None
    flags:     PrintFlags   = PrintFlags.NONE

    # ── Field Validators ──────────────────────────────────────────────────────

    @field_validator("variant", mode="before")
    @classmethod
    def validate_variant(cls, value: object) -> object:
        """
        Reject a variant that is present but blank.

        A blank string is not the same as None, but would be treated
        as a second primary print downstream.

        Parameters
        ----------
        value : `object`
            The raw variant value.

        Returns
        -------
        `object`
            The value unchanged.

        Raises
        ------
        `ValueError`
            If the value is a string that is empty after stripping.
        """
        if isinstance(value, str) and not value.strip():
            raise ValueError(
                "variant must be a non-blank name, or null for the "
                "primary print"
            )
        return value

    @field_validator("chance")
    @classmethod
    def validate_chance(cls, value: float | None) -> float | None:
        """
        Reject a chance outside 0–100.

        v1 checked only for negatives, so a typo'd `chance: 850`
        passed validation and then failed the primary-print
        resolution with a confusing "no room left" message.

        Parameters
        ----------
        value : `float` | `None`
            The raw chance value.

        Returns
        -------
        `float` | `None`
            The value unchanged.

        Raises
        ------
        `ValueError`
            If the value is negative or above 100.
        """
        if value is None:
            return None
        if not 0.0 <= value <= 100.0:
            raise ValueError(
                f"chance must be between 0 and 100, got {value!r}"
            )
        return value

    @field_validator("flags", mode="before")
    @classmethod
    def validate_flags(cls, value: object) -> PrintFlags:
        """
        Parse a list of flag names into a `PrintFlags` bitmask.

        Parameters
        ----------
        value : `object`
            A list of lowercase flag names, or None.

        Returns
        -------
        `PrintFlags`
            The parsed bitmask, `NONE` if the value was null or empty.

        Raises
        ------
        `ValueError`
            If the value isn't a list, or names an unknown flag.
        """
        if isinstance(value, PrintFlags):
            return value
        return PrintFlags.parse(as_list(value, "flags"))

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def is_primary(self) -> bool:
        """
        Whether this is the card's primary print.

        Returns
        -------
        `bool`
            True if `variant` is None.
        """
        return self.variant is None

    @property
    def label(self) -> str:
        """
        A short human-readable identifier for log messages.

        Returns
        -------
        `str`
            The variant name, or "primary".
        """
        return self.variant if self.variant is not None else "primary"
