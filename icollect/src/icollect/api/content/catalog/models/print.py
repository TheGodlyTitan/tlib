from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from lib.enums import PrintFlags
    from lib.types import (
        SeriesID,
        ExpansionID,
        SetID,
        CardID,
        PrintID,
    )
    from .card import Card
    from .set import Set
    from .expansion import Expansion
    from .series import Series


__all__ = (
    "Print",
)


@dataclass(frozen=True, slots=True, eq=False)
class Print:
    """
    A read-only snapshot of a PrintRow, wired into the catalog graph.

    Reaching anything above a print is a pointer hop, not a lookup:
    `print.card.set.expansion.series`. v1 instead denormalised six string
    fields onto every print — `series_id`, `series_name`, `expansion_id`,
    `expansion_name`, `set_id`, `set_name` — which the builder then
    failed to populate, making `Print` unconstructible and the whole
    cache unbuildable. The ancestors below are properties over `card`, so
    there is one source of truth and nothing to forget to pass.

    `eq=False` keeps identity comparison and hashing, which is what a
    cache of unique rows wants: two prints are the same print when they
    are the same object. Field-wise equality would also recurse through
    `card` and back, which cannot terminate.

    Attributes
    ----------
    id : `PrintID`
        Unique identifier. Equals `card_id` for the primary print.
    variant : `str` | `None`
        Display label for this variant, or None for the primary print.
    chance : `float`
        Draw chance relative to other prints of the same card.
    flags : `PrintFlags`
        Feature-eligibility and behaviour bitmask.
    image_url : `str` | `None`
        Variant-specific artwork, or None to fall back to the card's.
    card : `Card`
        The parent card. Wired during build.
    """

    # ── Identity ──────────────────────────────────────────────────────────────

    id:      PrintID
    variant: str | None

    # ── Metadata ──────────────────────────────────────────────────────────────

    chance:    float
    flags:     PrintFlags
    image_url: str | None

    # ── Parent ────────────────────────────────────────────────────────────────
    #
    # Populated by the builder's linking pass; see `catalog/builder.py`.
    # Declared with a default so the object can be constructed before its
    # parent exists — card and print reference each other, and one of the
    # two has to be built first.

    card: Card = field(default=None, repr=False)  # type: ignore[assignment]

    # ── Display ───────────────────────────────────────────────────────────────

    @property
    def name(self) -> str:
        """
        Display name — the card's name, with the variant in brackets.

        Returns
        -------
        `str`
            e.g. ``"Charizard"`` or ``"Charizard [Holofoil]"``.
        """
        if self.variant:
            return f"{self.card.name} [{self.variant}]"
        return self.card.name

    @property
    def is_primary(self) -> bool:
        """
        Whether this is the card's primary print.

        A print is primary when it carries no variant label; structurally
        its ID also equals the card's.
        """
        return self.variant is None

    @property
    def artwork_url(self) -> str | None:
        """
        This print's artwork, falling back to the parent card's.

        The fallback is the reason `image_url` exists as an override
        rather than a required field, and doing it here means no caller
        has to remember the rule.
        """
        return self.image_url or self.card.image_url

    # ── Ancestors ─────────────────────────────────────────────────────────────

    @property
    def set(self) -> Set:
        """The set this print's card belongs to."""
        return self.card.set

    @property
    def expansion(self) -> Expansion:
        """The expansion this print's card belongs to."""
        return self.card.set.expansion

    @property
    def series(self) -> Series:
        """The series this print's card belongs to."""
        return self.card.set.expansion.series

    @property
    def card_id(self) -> CardID:
        """The parent card's ID."""
        return self.card.id

    @property
    def set_id(self) -> SetID:
        """The owning set's ID."""
        return self.card.set.id

    @property
    def expansion_id(self) -> ExpansionID:
        """The owning expansion's ID."""
        return self.card.set.expansion.id

    @property
    def series_id(self) -> SeriesID:
        """The owning series' ID."""
        return self.card.set.expansion.series.id

    # ── Flags ─────────────────────────────────────────────────────────────────

    def has_flags(
        self,
        flags: PrintFlags,
        /, *,
        strict: bool = False,
    ) -> bool:
        """
        Check whether this print carries the given flag(s).

        Parameters
        ----------
        flags : `PrintFlags`
            The flag(s) to test for.
        strict : `bool`
            True requires `self.flags` to equal `flags` exactly, with no
            extra bits set. False (the default) returns True if any of
            the given flags are set.

        Returns
        -------
        `bool`
            Whether the test passed.
        """
        if strict:
            return self.flags == flags
        return bool(self.flags & flags)
