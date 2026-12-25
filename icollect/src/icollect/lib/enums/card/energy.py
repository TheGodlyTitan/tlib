from __future__ import annotations
from enum import (
    IntFlag
)


class CardEnergy(IntFlag):
    """
    Bitmask enum representing one or more Pokémon energy types.

    Cards can have multiple types simultaneously — e.g. a TAG TEAM card
    may be both FIRE and WATER. Values are stored as a BigInteger bitmask
    in the database via IntFlagType.
    """

    NONE      = 0
    COLORLESS = 1 << 0
    FIRE      = 1 << 1
    WATER     = 1 << 2
    GRASS     = 1 << 3
    LIGHTNING = 1 << 4
    FIGHTING  = 1 << 5
    PSYCHIC   = 1 << 6
    DARKNESS  = 1 << 7
    METAL     = 1 << 8
    DRAGON    = 1 << 9
    FAIRY     = 1 << 10

    @property
    def label(self) -> str:
        """Human-readable display label — e.g. LIGHTNING → 'Lightning'."""
        return self.name.title()

    @classmethod
    def default(cls) -> CardEnergy:
        """Return the default value — no types set."""
        return cls.NONE

    @classmethod
    def parse(cls, values: list[str]) -> CardEnergy:
        """
        Convert a list of type strings from YAML into an Energy bitmask.

        Parameters
        ----------
        values : `list[str]`
            List of energy type names. Case-insensitive.

        Returns
        -------
        `Energy`
            The combined bitmask of all specified values.

        Raises
        ------
        `ValueError`
            If an unknown energy values name is encountered.
        """
        result = cls.NONE
        for v in values:
            try:
                result |= cls[v.upper()]
            except KeyError:
                raise ValueError(
                    f"Unknown energy type {v!r} — valid values: "
                    f"{', '.join(m.name.lower() for m in cls if m is not cls.NONE)}"
                )
        return result
    
