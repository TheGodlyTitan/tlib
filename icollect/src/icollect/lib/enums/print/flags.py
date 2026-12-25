from __future__ import annotations
from enum import IntFlag


class PrintFlags(IntFlag):
    """
    Control flags for a card print.

    By default all flags are false — no restrictions, no special behaviours.
    Flags are explicitly set in the card's YAML config.
    """

    NONE = 0
    
    # ── Data ──────────────────────────────────────────────────────────────────

    PROMO = 1 << 0   # Promotional print — Black Star Promo
    ERROR = 1 << 1   # Known misprint/error variant of the card itself
    CHASE = 1 << 2   # Single print per set, MVP within the set
    
    # ── Wonder Swap ───────────────────────────────────────────────────────────

    UNSWAPPABLE = 1 << 5   # Cannot be swapped via Wonder Swap
    FEATURED    = 1 << 6   # Can be featured in Wonder Swap for boosted odds
    SWAPCAST    = 1 << 7   # Announce globally when received via Wonder Swap

    # ── Economy ───────────────────────────────────────────────────────────────

    UNTRADABLE    = 1 << 8   # Cannot be offered or received in a trade
    UNLISTABLE    = 1 << 9   # Cannot be listed on the marketplace
    UNAUCTIONABLE = 1 << 10 # Cannot be listed in the auction house
    ROTATING      = 1 << 11  # Eligible for the rotating shop

    # ── Player Features ───────────────────────────────────────────────────────

    UNGRADABLE    = 1 << 12  # Cannot be submitted for grading
    UNSHOWCASABLE = 1 << 13 # Cannot be displayed in a player's showcase
    UNWISHABLE    = 1 << 14  # Cannot be added to a player's wishlist
    UNALERTABLE   = 1 << 15  # Cannot be added to a player's pull alert list
    UNFORGEABLE   = 1 << 16  # Cannot be submitted for foil forging


    @classmethod
    def default(cls) -> PrintFlags:
        """No flags set — all systems open, no special behaviours."""
        return cls.NONE     
    
    @classmethod
    def parse(cls, flags: list[str] | None) -> PrintFlags:
        """
        Parse a flags list from YAML into a PrintFlags bitmask.

        Each entry in the list is a lowercase flag name to enable.
        Unlisted flags default to False. Pass None (or an empty list)
        to return NONE.

        Parameters
        ----------
        flags : `list[str]` | `None`
            A list of lowercase flag names to enable.
            Pass None to return an empty bitmask.

        Returns
        -------
        `PrintFlags`
            The parsed bitmask.

        Raises
        ------
        `ValueError`
            If an unknown flag name is encountered, or a duplicate
            flag name appears in the list.
        """
        if not flags:
            return cls(0)

        flag_lookup = {
            flag.name.lower(): flag
            for flag in cls
            if flag is not cls.NONE
        }

        seen: set[str] = set()
        result = cls(0)

        for name in flags:
            if name not in flag_lookup:
                raise ValueError(
                    f"Unknown flag {name!r} — valid flags: {', '.join(sorted(flag_lookup))}"
                )
            if name in seen:
                raise ValueError(f"Duplicate flag {name!r} in flags list")
            seen.add(name)
            result |= flag_lookup[name]

        return result

    def apply(self, name: str, value: bool) -> PrintFlags:
        """
        Apply a single named flag override to this bitmask.

        Parameters
        ----------
        name : `str`
            The lowercase flag name to apply.
        value : `bool`
            True to set the flag, False to clear it.

        Returns
        -------
        `PrintFlags`
            The updated bitmask.

        Raises
        ------
        `ValueError`
            If the flag name is not recognised.
        """
        flag_lookup = {
            flag.name.lower(): flag
            for flag in type(self)
            if flag is not type(self).NONE
        }
        flag = flag_lookup.get(name)
        if flag is None:
            raise ValueError(
                f"Unknown flag {name!r} — valid flags: {', '.join(sorted(flag_lookup))}"
            )
        return self | flag if value else self & ~flag
    
    @property
    def is_promo(self) -> bool:
        """Whether this print is a promotional print."""
        return bool(self & PrintFlags.PROMO)
    
    @property
    def is_error(self) -> bool:
        """Whether this print is a erronous or a misprint."""
        return bool(self & PrintFlags.ERROR)
    
    @property
    def is_chase(self) -> bool:
        """Whether this print is flagged as a chase"""
        return bool(self & PrintFlags.CHASE)