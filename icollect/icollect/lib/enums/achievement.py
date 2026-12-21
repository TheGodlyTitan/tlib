from __future__ import annotations
from enum import (
    StrEnum,
    IntEnum,
    auto,
)

from .card import CardRarity


__all__ = (
    "AchievementDifficulty",
    "AchievementGroup",
    "AchievementStat",
)


class AchievementStat(StrEnum):
    """
    Identifies a per-player counter an achievement is judged on.

    Values are stored as lowercase slugs in `player_stats`, one row
    per player per member.

    The set is closed on purpose
    ----------------------------
    A counter is moved by the service that owns the action it counts,
    so a definition naming a counter nothing moves would sit at zero
    for good. Naming every counter here is what lets such a definition
    be refused at startup rather than shipped unearnable.

    A member is therefore added together with the bump that fills it,
    never ahead of one.

    Members
    -------
    DRAWS_TOTAL:
        Every card drawn, whatever its rarity.
    DRAWS_COMMON:
        Cards drawn at a common rarity, TCG or Pocket.
    DRAWS_UNCOMMON:
        Cards drawn at an uncommon rarity, TCG or Pocket.
    DRAWS_RARE:
        Cards drawn at a rare rarity, TCG or Pocket.
    DRAWS_DUPLICATE:
        Cards drawn whose print the player already owned a copy of.
    DRAWS_RARE_STREAK:
        Cards drawn at rare or better in an unbroken run, reset to
        zero by the first draw below rare. The one counter here that
        goes down, which is what a streak is.
    """

    DRAWS_TOTAL       = auto()
    DRAWS_COMMON      = auto()
    DRAWS_UNCOMMON    = auto()
    DRAWS_RARE        = auto()
    DRAWS_DUPLICATE   = auto()
    DRAWS_RARE_STREAK = auto()

    # ── Buckets ───────────────────────────────────────────────────────────────

    @classmethod
    def for_rarity(cls, rarity: CardRarity, /) -> AchievementStat | None:
        """
        Return the counter a drawn rarity belongs to.

        Here rather than in the draw service because two callers read
        it: the bump that moves the counter, and the event that says
        which counters a draw advanced. Both have to name the same
        bucket or a definition becomes unearnable.

        Parameters
        ----------
        rarity : `CardRarity`
            The rarity drawn.

        Returns
        -------
        `AchievementStat` | `None`
            The bucket, or None for a rarity no bucket holds. A holo, a
            promo and everything above rare all fall through: an
            achievement for one of those needs its own member and the
            bump that fills it, not a bucket widened to hold it.
        """
        if rarity.is_common():
            return cls.DRAWS_COMMON
        if rarity.is_uncommon():
            return cls.DRAWS_UNCOMMON
        if rarity.is_rare():
            return cls.DRAWS_RARE
        return None

    @classmethod
    def streak_for_rarity(cls, rarity: CardRarity, /) -> AchievementStat | None:
        """
        Return the streak counter a drawn rarity continues.

        Read by the bump and by the event, like `for_rarity`, and by
        one more caller: a rarity this answers None for is what breaks
        the streak, so the bump resets the counter it names rather
        than skipping it.

        Parameters
        ----------
        rarity : `CardRarity`
            The rarity drawn.

        Returns
        -------
        `AchievementStat` | `None`
            `DRAWS_RARE_STREAK` for rare or better, None for anything
            under it. A promo is under it: it is not a rarity a player
            worked up to.
        """
        if rarity.is_rare() or rarity.is_rare_plus():
            return cls.DRAWS_RARE_STREAK
        return None


class AchievementGroup(StrEnum):
    """
    Identifies the area of the game an achievement belongs to.

    Every definition carries one, because the page navigates by group:
    an ungrouped entry would have no select option to sit under, so a
    missing group fails startup rather than leaving a hole in the
    screen. `MISC` is the home for anything that fits nothing.

    A member arrives with its feature
    ---------------------------------
    A group with no achievements behind it is an empty option, and the
    icon registry wants a key per member, so a member is added
    together with the definitions that fill it.

    Members
    -------
    `DRAW`       - Drawing random cards.
    `COLLECTION` - What a player owns, and the binder holding it.
    `ECONOMY`    - Currency earned, spent and moved.
    `MISC`       - Anything spanning several areas, or none of them.
    """

    DRAW       = auto()
    COLLECTION = auto()
    ECONOMY    = auto()
    MISC       = auto()
    # MARKET   = auto()  # Not implemented
    # AUCTIONS = auto()  # Not implemented
    # EXCHANGE = auto()  # Not implemented
    # GRADING  = auto()  # Not implemented

    # ── Display ───────────────────────────────────────────────────────────────

    @property
    def label(self) -> str:
        """
        Human-readable label, e.g. `COLLECTION` -> "Collection".

        Read twice, by the group select and by the page heading above
        the rows it filtered to, which is why it is here rather than
        spelled at either one.

        Returns
        -------
        `str`
            The capitalised member name. Every member is one word, so
            this needs no table the way `PlayMode.label` does.
        """
        return self.value.capitalize()


class AchievementDifficulty(IntEnum):
    """
    Labels how hard an achievement is to earn.

    Ordered rather than named so a tier compares against another, and
    accepted by name as well as by number: `achievements.yml` writes
    `difficulty: hard`, which an operator reads at a glance where a
    `3` would send them to this file.

    Display metadata only
    ---------------------
    No trigger reads it. Relabelling a tier changes what a row shows
    and never who can earn it.

    Members
    -------
    `EASY`       - Attainable through ordinary play.
    `MODERATE`   - Some effort, or consistent participation.
    `HARD`       - Significant effort.
    `EXTREME`    - Exceptional dedication, or deep progression.
    `IMPOSSIBLE` - An extraordinary accomplishment, or sheer luck.
    """

    EASY       = 1
    MODERATE   = 2
    HARD       = 3
    EXTREME    = 4
    IMPOSSIBLE = 5

    @classmethod
    def _missing_(cls, value: object) -> AchievementDifficulty | None:
        """
        Resolve a member name, so the YAML can write one.

        Reached only when the value is not one of the numbers, which
        is every read of the shipped file. Returning None leaves the
        enum to raise its own `ValueError`, and Pydantic to report it
        against the field.
        """
        if isinstance(value, str):
            return cls.__members__.get(value.upper())
        return None
