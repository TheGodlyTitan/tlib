from __future__ import annotations
from enum import IntFlag


class CardSubtypes(IntFlag):
    """
    Bitmask enum representing one or more subtypes of a card.

    Cards can have multiple subtypes simultaneously — e.g. a Pokémon
    can be both BASIC and RADIANT. Values are stored as a BigInteger
    bitmask in the database via IntFlagType.
    """

    NONE                   = 0
    BASIC                  = 1 << 0
    STAGE_1                = 1 << 1
    STAGE_2                = 1 << 2
    BABY                   = 1 << 3
    LEVEL_UP               = 1 << 4
    RESTORED               = 1 << 5
    ETERNAMAX              = 1 << 6
    EX_UPPER               = 1 << 7 # Maybe remove for regular "IntFlag.EX" // "EX" v. "ex" (Modern)
    EX                     = 1 << 8
    STAR                   = 1 << 9
    SP                     = 1 << 10
    PRIME                  = 1 << 11
    LEGEND                 = 1 << 12
    BREAK                  = 1 << 13
    MEGA                   = 1 << 14
    GX                     = 1 << 15
    TAG_TEAM               = 1 << 16
    PRISM_STAR             = 1 << 17
    ULTRA_BEAST            = 1 << 18
    V                      = 1 << 19
    VMAX                   = 1 << 20
    VSTAR                  = 1 << 21
    V_UNION                = 1 << 22
    RADIANT                = 1 << 23
    TERA                   = 1 << 24
    TEAM_PLASMA            = 1 << 25
    ANCIENT                = 1 << 26
    FUTURE                 = 1 << 27
    RAPID_STRIKE           = 1 << 28
    SINGLE_STRIKE          = 1 << 29
    FUSION_STRIKE          = 1 << 30
    SUPPORTER              = 1 << 31
    ITEM                   = 1 << 32
    STADIUM                = 1 << 33
    POKEMON_TOOL           = 1 << 34
    POKEMON_TOOL_F         = 1 << 35
    TECHNICAL_MACHINE      = 1 << 36
    ACE_SPEC               = 1 << 37
    ROCKETS_SECRET_MACHINE = 1 << 38
    GOLDENROD_GAME_CORNER  = 1 << 39
    SPECIAL                = 1 << 40

    @classmethod
    def default(cls) -> CardSubtypes:
        """
        Return the default value.

        Parameters
        ----------
        None

        Returns
        -------
        CardSubtypes
            NONE — no subtypes set.
        """
        return cls.NONE

    @classmethod
    def parse(cls, subtypes: list[str]) -> CardSubtypes:
        """
        Convert a list of subtype labels from YAML into a CardSubtypes
        bitmask. Matching is case-insensitive.

        Parameters
        ----------
        subtypes : list[str]
            List of subtype display labels (e.g. "Stage 1", "GX").

        Returns
        -------
        CardSubtypes
            The combined bitmask of all specified subtypes.

        Raises
        ------
        ValueError
            If an unknown subtype label is encountered.
        """
        by_label = {
            cls._label_for(member).lower(): member
            for member in cls
            if member is not cls.NONE
        }
        result = cls.NONE
        for s in subtypes:
            flag = by_label.get(s.lower())
            if flag is None:
                raise ValueError(
                    f"Unknown subtype {s!r} — valid subtypes: "
                    f"{', '.join(sorted(by_label))}"
                )
            result |= flag
        return result

    @property
    def label(self) -> str:
        """
        Human-readable display label for a single subtype flag.

        Reads the name of one set bit, so this is for a member rather
        than a mask: a value with several bits set has no `name` and
        raises. `labels` is the one to call on a card's own value.
        """
        return self._label_for(self)

    @property
    def labels(self) -> list[str]:
        """
        Human-readable display labels for every flag set on this
        value.

        Parameters
        ----------
        None

        Returns
        -------
        list[str]
            The display label of each individual subtype flag set on
            this value — one label per set bit, in member-definition
            order.
        """
        return [
            self._label_for(member)
            for member in CardSubtypes
            if member is not CardSubtypes.NONE and member in self
        ]

    @staticmethod
    def _label_for(member: CardSubtypes) -> str:
        """Return the canonical display label for a single subtype member."""
        default = member.name.replace("_", " ").title()
        return _LABEL_EXCEPTIONS.get(member, default)

_LABEL_EXCEPTIONS: dict[CardSubtypes, str] = {
    CardSubtypes.EX_UPPER:               "EX",
    CardSubtypes.EX:                     "ex",
    CardSubtypes.LEVEL_UP:               "Level-Up",
    CardSubtypes.LEGEND:                 "LEGEND",
    CardSubtypes.BREAK:                  "BREAK",
    CardSubtypes.MEGA:                   "MEGA",
    CardSubtypes.GX:                     "GX",
    CardSubtypes.TAG_TEAM:               "TAG TEAM",
    CardSubtypes.VMAX:                   "VMAX",
    CardSubtypes.VSTAR:                  "VSTAR",
    CardSubtypes.V_UNION:                "V-UNION",
    CardSubtypes.ACE_SPEC:               "ACE SPEC",
    CardSubtypes.POKEMON_TOOL:           "Pokémon Tool",
    CardSubtypes.POKEMON_TOOL_F:         "Pokémon Tool F",
    CardSubtypes.ROCKETS_SECRET_MACHINE: "Rocket's Secret Machine",
}
