from __future__ import annotations
from typing import TYPE_CHECKING
import uuid

import pytest
import pytest_asyncio

from database.repositories import DrawHistoryRepository
from api.achievements import (
    AchievementsAPIConfig,
    AchievementService,
    AchievementIndex,
)

from ...database.factories import (
    build_expansion,
    build_pokedex,
    build_series,
    build_player,
    build_card,
    build_set,
)
from ...database.helpers import persist

if TYPE_CHECKING:
    from typing import Any
    from database.models import Player
    from database.types import AsyncSession


# The service runs against the real schema on in-memory SQLite, through
# `engine` and `session` in the root conftest. Nothing is faked: what
# `evaluate` does is read counters and the draw log, decide, and write
# rows, and a faked repository would assert nothing about the one
# invariant worth having — that a second evaluation of the same event
# earns nothing, because the row is already there.
#
# The definitions are written per test rather than taken from
# `achievements.yml`. The shipped file is content and its targets move;
# a suite pinned to a target of 100 would fail the day someone retunes
# it, and `test_config.py` is where the real file is already loaded.
#
# `make_seen` persists the content chain a Pokédex read needs.
# `card_pokedex` holds a foreign key to `cards`, so a number the player
# has "drawn" needs a real card under it, and the test engine enforces
# foreign keys.


PLAYER_ID = 700_001


# ── Definitions ───────────────────────────────────────────────────────────────

def count_stat(
    achievement_id: str,
    stat:           str,
    target:         int,
    **overrides:    Any,
) -> dict[str, Any]:
    """
    A `count_stat` definition, as the YAML writes one.

    Parameters
    ----------
    achievement_id : `str`
        The id, which is also the name and description.
    stat : `str`
        The counter it reads.
    target : `int`
        The figure the counter is measured against.
    **overrides : `Any`
        Any other field on a definition.

    Returns
    -------
    `dict[str, Any]`
        The raw definition.
    """
    return {
        "id":          achievement_id,
        "name":        achievement_id,
        "description": achievement_id,
        "group":       "draw",
        "difficulty":  "easy",
        "trigger": {
            "method":     "count_stat",
            "stat":       stat,
            "comparison": "gte",
            "target":     target,
        },
    } | overrides


def seen_pokedex(
    achievement_id: str,
    numbers:        list[int],
    comparison:     str = "all",
    **overrides:    Any,
) -> dict[str, Any]:
    """
    A `seen_pokedex` definition, as the YAML writes one.

    Parameters
    ----------
    achievement_id : `str`
        The id, which is also the name and description.
    numbers : `list[int]`
        The Pokédex numbers it looks for.
    comparison : `str`
        ALL requires every number; ANY requires one.
    **overrides : `Any`
        Any other field on a definition.

    Returns
    -------
    `dict[str, Any]`
        The raw definition.
    """
    return {
        "id":          achievement_id,
        "name":        achievement_id,
        "description": achievement_id,
        "group":       "draw",
        "difficulty":  "easy",
        "trigger": {
            "method":     "seen_pokedex",
            "numbers":    numbers,
            "comparison": comparison,
        },
    } | overrides


def triggered(
    achievement_id: str,
    trigger:        dict[str, Any],
    **overrides:    Any,
) -> dict[str, Any]:
    """
    A definition carrying a trigger written out in full.

    For the five methods that read neither a counter nor a Pokedex
    set. Each states its own field set and the file carries one
    definition of each, so one builder taking the trigger whole beats
    a builder per method.

    Parameters
    ----------
    achievement_id : `str`
        The id, which is also the name and description.
    trigger : `dict[str, Any]`
        The trigger, including its `method`.
    **overrides : `Any`
        Any other field on a definition.

    Returns
    -------
    `dict[str, Any]`
        The raw definition.
    """
    return {
        "id":          achievement_id,
        "name":        achievement_id,
        "description": achievement_id,
        "group":       "draw",
        "difficulty":  "easy",
        "trigger":     trigger,
    } | overrides


def index_of(*definitions: dict[str, Any]) -> AchievementIndex:
    """
    Build an index over definitions written as raw YAML mappings.

    Validated on the way through, so a test cannot index a definition
    startup would have refused.

    Parameters
    ----------
    *definitions : `dict[str, Any]`
        The raw definitions, in file order.

    Returns
    -------
    `AchievementIndex`
        The index.
    """
    config = AchievementsAPIConfig.model_validate({
        "definitions": list(definitions),
    })
    return AchievementIndex(config.definitions)


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def make_service(session: AsyncSession):
    """
    Build an `AchievementService` over definitions of the test's
    choosing.

    The unlock curve is empty. A reward's XP goes through
    `LevelingService` so a level crossing writes the unlocks that
    level carries, and which unlocks those are is the levels suite's
    subject rather than this one's.
    """
    def make(
        *definitions: dict[str, Any],
        enabled: bool = True,
    ) -> AchievementService:
        return AchievementService(
            session,
            index   = index_of(*definitions),
            unlocks = {},
            enabled = enabled,
        )
    return make


@pytest_asyncio.fixture
async def player(session: AsyncSession) -> Player:
    """
    One registered player, for the foreign keys to accept.

    `player_achievements` and `player_stats` both hold one against
    `players`, so every row this suite writes needs an account behind
    it.
    """
    row = build_player(id=PLAYER_ID)
    await persist(session, row)
    return row


@pytest.fixture
def make_seen(session: AsyncSession):
    """
    Record the player as having drawn a card of each of these Pokédex
    numbers.

    One card per number, each under one shared set, because the read
    joins `draw_history` to `card_pokedex` and both ends have to be
    real rows.
    """
    async def make(player_id: int, *numbers: int) -> None:
        series = build_series()
        await persist(session, series)

        expansion = build_expansion(series.id)
        await persist(session, expansion)

        set_ = build_set(expansion.id)
        await persist(session, set_)

        history = DrawHistoryRepository(session)

        for number in numbers:
            card = build_card(set_.id)
            await persist(session, card, build_pokedex(card.id, number))

            await history.record(
                player_id = player_id,
                print_id  = f"{card.id}_1",
                card_id   = card.id,
                copy_id   = uuid.uuid4(),
                pool_id   = "standard",
            )
    return make
