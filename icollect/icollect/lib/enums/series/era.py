from __future__ import annotations
from datetime import date
from enum import IntEnum


class SeriesEra(IntEnum):
    """
    Represents the release era of a Pokémon TCG series.

    Used to group and filter series by their approximate release
    period. A series' era is derived from its release date by
    `from_release_date` rather than authored, and stored as an integer
    in the database.

    Members
    -------
    VINTAGE:    Early sets — Base Set through Neo era.
    CLASSIC:    Mid-period sets — EX through HeartGold & SoulSilver.
    MODERN:     Current era — Black & White onwards.
    """

    VINTAGE = 1
    CLASSIC = 2
    MODERN  = 3

    @property
    def label(self) -> str:
        """Human-readable label — e.g. VINTAGE → 'Vintage'."""
        return self.name.capitalize()

    @property
    def full_label(self) -> str:
        """Full label with era suffix — e.g. VINTAGE → 'Vintage Era'."""
        return f"{self.label} Era"

    @classmethod
    def from_str(cls, value: str) -> SeriesEra:
        """Parse a string into an era — case insensitive."""
        return cls[value.upper()]

    @classmethod
    def from_release_date(cls, release_date: date) -> SeriesEra:
        """
        Return the era a release date falls in.

        Parameters
        ----------
        release_date : `date`
            The series' release date.

        Returns
        -------
        `SeriesEra`
            The era whose span contains the date. A date before the EX
            era opened is `VINTAGE`.
        """
        if release_date >= _MODERN_START:
            return cls.MODERN
        if release_date >= _CLASSIC_START:
            return cls.CLASSIC
        return cls.VINTAGE


# Release date of the series that opened each era: EX and Black & White.
_CLASSIC_START = date(2003, 7, 18)
_MODERN_START  = date(2011, 4, 25)
