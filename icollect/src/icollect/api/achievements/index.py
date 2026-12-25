from __future__ import annotations
from typing import TYPE_CHECKING
from collections import defaultdict

from .triggers import (
    SeenPokedexTrigger,
    CountStatTrigger,
)

if TYPE_CHECKING:
    from typing import (
        Collection,
        Iterable,
        Sequence,
    )
    from lib.enums import AchievementStat
    from .config import AchievementDefinition
    from .types import AchievementEvent


__all__ = (
    "AchievementIndex",
    "achievement_index",
    "configure_index",
)


class AchievementIndex:
    """
    Every definition, arranged so an event answers with the few it
    could have advanced.

    Built once from the loaded config and shared for the process.
    `count_stat` is keyed by the counter it reads and `seen_pokedex`
    by each number it looks for; the other five triggers judge the
    action or the set the player already holds, and are candidates on
    every event that is not empty. The keying assumes the draw is the
    only producer of events: a second one would want a key naming the
    action.

    Reads neither the player nor the database. `candidates` narrows by
    what the file says, and the service decides what is earned.

    Parameters
    ----------
    definitions : `Sequence[AchievementDefinition]`
        Every definition, in file order. The order is kept: it is the
        order the page groups by and the order candidates come back
        in, so a ladder is evaluated from its lowest tier upwards.
    """

    def __init__(self, definitions: Sequence[AchievementDefinition]) -> None:
        self._definitions = tuple(definitions)
        self._by_id       = {defn.id: defn for defn in self._definitions}
        self._order       = {
            defn.id: position
            for position, defn in enumerate(self._definitions)
        }

        by_stat:   dict[AchievementStat, list[AchievementDefinition]]
        by_number: dict[int, list[AchievementDefinition]]

        by_stat   = defaultdict(list)
        by_number = defaultdict(list)
        always    = []

        for definition in self._definitions:
            match definition.trigger:
                case CountStatTrigger() as trigger:
                    by_stat[trigger.stat].append(definition)
                case SeenPokedexTrigger() as trigger:
                    for number in trigger.numbers:
                        by_number[number].append(definition)
                case _:
                    always.append(definition)

        self._by_stat   = dict(by_stat)
        self._by_number = dict(by_number)
        self._always    = tuple(always)

    # ── Reads ─────────────────────────────────────────────────────────────────

    @property
    def definitions(self) -> tuple[AchievementDefinition, ...]:
        """Every definition, in file order."""
        return self._definitions

    def get(self, achievement_id: str, /) -> AchievementDefinition | None:
        """
        Return one definition by id.

        Returns
        -------
        `AchievementDefinition` | `None`
            The definition, or None when the file no longer carries
            the id, which a player can still hold a row for. See
            `PlayerAchievement`.
        """
        return self._by_id.get(achievement_id)

    # ── Candidates ────────────────────────────────────────────────────────────

    def candidates(
        self,
        event:  AchievementEvent,
        *,
        earned: Collection[str],
    ) -> list[AchievementDefinition]:
        """
        Return the definitions this event could newly have earned.

        Narrowed by what the event touched, then by what the player
        already holds, then by what is still behind an unearned
        prerequisite. A prerequisite is judged against what they held
        before this evaluation, so an achievement and the one it
        requires are never earned by the same event; the next action
        earns the second.

        Parameters
        ----------
        event : `AchievementEvent`
            What just happened.
        earned : `Collection[str]`
            The ids the player already holds. Membership is tested per
            candidate, so pass a set.

        Returns
        -------
        `list[AchievementDefinition]`
            The candidates, in file order, without duplicates. A
            definition matching on both a counter and a number appears
            once.
        """
        matched: dict[str, AchievementDefinition] = {}

        if not event.is_empty:
            self._collect(matched, self._always)

        for stat in event.stats:
            self._collect(matched, self._by_stat.get(stat, ()))

        for number in event.numbers:
            self._collect(matched, self._by_number.get(number, ()))

        reachable = [
            definition
            for definition in matched.values()
            if definition.id not in earned
            and (
                definition.requires is None
                or definition.requires in earned
            )
        ]

        return sorted(reachable, key=lambda defn: self._order[defn.id])

    @staticmethod
    def _collect(
        matched:     dict[str, AchievementDefinition],
        definitions: Iterable[AchievementDefinition],
    ) -> None:
        """
        Add definitions to the match set, keyed by id.

        Keyed so a definition reached through both keys is evaluated
        once. `matched` is mutated in place.
        """
        for definition in definitions:
            matched[definition.id] = definition


# ── Shared State ──────────────────────────────────────────────────────────────

_INDEX = AchievementIndex(())


def achievement_index() -> AchievementIndex:
    """
    Return the index this process shares.

    Unconfigured, it indexes nothing, so every event answers with no
    candidates and `evaluate` returns an empty list. A caller does not
    branch on whether the achievements section is there.
    """
    return _INDEX


def configure_index(
    definitions: Sequence[AchievementDefinition],
    /,
) -> AchievementIndex:
    """
    Replace the shared index with one built from the definitions.

    Called once at startup by `iCollectAPI`, which is the only caller
    that should: nothing else replaces the loaded config while the bot
    runs.

    Parameters
    ----------
    definitions : `Sequence[AchievementDefinition]`
        Every definition, in file order.

    Returns
    -------
    `AchievementIndex`
        The new shared index.
    """
    global _INDEX
    _INDEX = AchievementIndex(definitions)
    return _INDEX
