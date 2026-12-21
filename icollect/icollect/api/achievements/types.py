from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import (
    dataclass,
    field,
)
from datetime import (
    datetime,
    UTC,
)

from zoneinfo import ZoneInfo

from lib.enums import AchievementStat

if TYPE_CHECKING:
    from typing import (
        Iterable,
        Mapping,
    )
    from datetime import date
    from lib.enums import (
        AchievementGroup,
        CardRarity,
    )
    from lib.types import CardID
    from .config import AchievementDefinition


__all__ = (
    "AchievementProgress",
    "AchievementEntry",
    "AchievementBoard",
    "AchievementEvent",
)


@dataclass(frozen=True, slots=True)
class AchievementEvent:
    """
    What just happened, in the terms the index reads.

    A service that has finished an action raises one of these, and the
    index answers with the definitions that action could have
    advanced. There is no member per action: an action that moves the
    same counters is the same event, and a new feature raises one by
    naming its own counters.

    Attributes
    ----------
    stats : `frozenset[AchievementStat]`
        The counters the action moved. Empty advances no count ladder.
    numbers : `frozenset[int]`
        The Pokédex numbers the action put in front of the player.
        Empty advances no set-coverage definition.
    card_id : `CardID` | `None`
        The card the action put in front of the player, for a trigger
        asking whether they have had it before. None for an action
        that produced no card.
    at : `datetime`
        When the action happened, which is what a trigger reading the
        clock is judged against. Defaults to now, because an event
        raised without a time is being raised as it happens.
    """

    stats:   frozenset[AchievementStat] = frozenset()
    numbers: frozenset[int]             = frozenset()
    card_id: CardID | None              = None
    at:      datetime                   = field(
        default_factory = lambda: datetime.now(UTC),
    )

    @property
    def is_empty(self) -> bool:
        """
        Whether the event names no counter, number or card.

        What the index asks before it offers the definitions that
        judge the action rather than the player.
        """
        return not (self.stats or self.numbers or self.card_id)

    # ── Constructors ──────────────────────────────────────────────────────────

    @classmethod
    def for_draw(
        cls,
        rarity:    CardRarity,
        pokedex:   Iterable[int],
        *,
        card_id:   CardID,
        at:        datetime,
        duplicate: bool,
    ) -> AchievementEvent:
        """
        Build the event a committed draw raises.

        The counters named here must be the ones `DrawService` bumps:
        a counter this event omits leaves the definitions reading it
        unearnable until some later action happens to name it.

        Parameters
        ----------
        rarity : `CardRarity`
            The rarity drawn.
        pokedex : `Iterable[int]`
            The Pokédex numbers on the card drawn. A card can carry
            several, and a card carrying none contributes nothing.
        card_id : `CardID`
            The card drawn.
        at : `datetime`
            When the draw happened, from the log entry rather than
            from the clock at evaluation time.
        duplicate : `bool`
            Whether the player already owned a copy of the print.

        Returns
        -------
        `AchievementEvent`
            The event.
        """
        stats  = {AchievementStat.DRAWS_TOTAL}
        bucket = AchievementStat.for_rarity(rarity)
        streak = AchievementStat.streak_for_rarity(rarity)

        if bucket is not None:
            stats.add(bucket)

        if streak is not None:
            stats.add(streak)

        if duplicate:
            stats.add(AchievementStat.DRAWS_DUPLICATE)

        return cls(
            stats   = frozenset(stats),
            numbers = frozenset(pokedex),
            card_id = card_id,
            at      = at,
        )


@dataclass(frozen=True, slots=True)
class AchievementProgress:
    """
    Everything the candidate triggers need to judge one player.

    Read once per evaluation and handed to every trigger, so twelve
    count ladders reading the same counter cost one read rather than
    twelve. What is in it is decided by the candidates: a counter no
    candidate names is not read, and `seen` is scoped to the numbers
    the candidates actually look for. The event is carried here too,
    so a trigger judging the action takes the same one argument a
    counter trigger does.

    Attributes
    ----------
    stats : `Mapping[AchievementStat, int]`
        Counter to its value, zero-filled for a counter the player has
        no row for.
    seen : `frozenset[int]`
        Which of the Pokédex numbers the candidates asked about the
        player has drawn a card of.
    event : `AchievementEvent`
        What the player just did.
    earned : `frozenset[str]`
        The ids they already held when the evaluation started, which
        is the one read every evaluation makes anyway.
    registered_at : `datetime` | `None`
        When their account was created, or None when no candidate
        asked and nothing was read.
    active_days : `frozenset[date]`
        The days inside the window the candidates asked about that
        they drew on, plus the day of the event. Measured in
        `timezone`.
    recent_cards : `tuple[CardID, ...]`
        The cards of their last few draws, newest first, over the
        widest window the candidates asked about. The draw being
        judged is not in it.
    timezone : `ZoneInfo`
        The zone the player keeps, from their `ACCOUNT_TIMEZONE`.
        Every day and every clock time read off this progress is
        measured in it. Defaults to UTC, which is the setting's own
        default.
    """

    stats: Mapping[AchievementStat, int]
    seen:  frozenset[int]

    event:         AchievementEvent   = field(
        default_factory = AchievementEvent,
    )
    earned:        frozenset[str]     = frozenset()
    registered_at: datetime | None    = None
    active_days:   frozenset[date]    = frozenset()
    recent_cards:  tuple[CardID, ...] = ()
    timezone:      ZoneInfo           = ZoneInfo("Etc/UTC")

    # ── The Player's Clock ────────────────────────────────────────────────────

    @property
    def at_local(self) -> datetime:
        """
        When the action happened, on the player's own clock.

        What every trigger reading a day or a time is judged against,
        so none of them does timezone arithmetic of its own. `event.at`
        is the instant and stays the record.
        """
        return self.event.at.astimezone(self.timezone)


@dataclass(frozen=True, slots=True)
class AchievementEntry:
    """
    One row on the achievements page.

    Attributes
    ----------
    definition : `AchievementDefinition`
        What the achievement is, as the file defines it.
    earned_at : `datetime` | `None`
        When the player earned it, or None if they have not.
    """

    definition: AchievementDefinition
    earned_at:  datetime | None = None

    @property
    def is_earned(self) -> bool:
        """Whether the player holds this one."""
        return self.earned_at is not None


@dataclass(frozen=True, slots=True)
class AchievementBoard:
    """
    One player's achievements, as the page shows them.

    Assembled in one service call rather than read field by field, so
    the page renders from a value that cannot half-change under it.

    `total` and `earned` count visible definitions only. An earned
    hidden one is listed and moves neither figure, so `entries` can be
    longer than `total`. A row naming a definition the file no longer
    carries is dropped from `entries` and counted nowhere; the row
    itself is untouched.

    Attributes
    ----------
    entries : `tuple[AchievementEntry, ...]`
        Every achievement the player may see, in file order: the
        visible ones whether earned or not, plus the hidden ones they
        have earned.
    earned : `int`
        How many visible definitions they hold.
    total : `int`
        How many visible definitions there are.
    """

    entries: tuple[AchievementEntry, ...] = ()
    earned:  int = 0
    total:   int = 0

    @property
    def is_empty(self) -> bool:
        """Whether there is nothing at all to show."""
        return not self.entries

    @property
    def groups(self) -> tuple[AchievementGroup, ...]:
        """
        The groups the board has an entry in, in file order.

        What the page offers to navigate between. A group the file
        defines nothing for is not somewhere a player can go, so it is
        read off the entries rather than off the enum.
        """
        groups = (entry.definition.group for entry in self.entries)
        return tuple(dict.fromkeys(groups))

    # ── Narrowing ─────────────────────────────────────────────────────────────

    def for_group(self, group: AchievementGroup | None, /) -> AchievementBoard:
        """
        Return the board narrowed to one group.

        A slice of what is already in memory; nothing goes back to the
        database. The standing is recounted against the group, by the
        counting rule above.

        Parameters
        ----------
        group : `AchievementGroup` | `None`
            The group to narrow to. None returns the board unchanged,
            which is what an empty board gets: there is no group on
            screen because there is nothing on screen.

        Returns
        -------
        `AchievementBoard`
            The narrowed board, or this one.
        """
        if group is None:
            return self

        entries = tuple(
            entry for entry in self.entries
            if entry.definition.group is group
        )
        visible = [
            entry for entry in entries if not entry.definition.hidden
        ]

        return AchievementBoard(
            entries = entries,
            earned  = sum(1 for entry in visible if entry.is_earned),
            total   = len(visible),
        )
