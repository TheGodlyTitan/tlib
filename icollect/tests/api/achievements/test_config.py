from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import time
from pathlib import Path

from pydantic import ValidationError
import pytest

from lib.enums import (
    AchievementDifficulty,
    AchievementStat,
)

from api.achievements import (
    EarnedAchievementsTrigger,
    AccountAnniversaryTrigger,
    AchievementDefinition,
    RepeatedDrawTrigger,
    SeenPokedexTrigger,
    AchievementsAPIConfig,
    TimeWindowTrigger,
    DayStreakTrigger,
    CountStatTrigger,
)
from config import ICollectConfig

if TYPE_CHECKING:
    from typing import Any


_SHIPPED = Path(__file__).resolve().parents[3] / "config" / "icollect.yml"
"""The index the application actually ships."""


def _definition(**overrides: Any) -> dict[str, Any]:
    """The smallest definition that validates, before any override."""
    return {
        "id":          "draw_one",
        "name":        "First Draw",
        "description": "Draw a card",
        "group":       "draw",
        "difficulty":  "easy",
        "trigger": {
            "method":     "count_stat",
            "stat":       "draws_total",
            "comparison": "gte",
            "target":     1,
        },
    } | overrides


@pytest.fixture(autouse=True)
def _credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    # `compose_yaml` reads both out of the environment, because each
    # embeds a secret and neither is ever written to a config file.
    monkeypatch.setenv("ICOLLECT_DISCORD_TOKEN", "a-token")
    monkeypatch.setenv(
        "ICOLLECT_DATABASE_URL", "sqlite+aiosqlite:///:memory:",
    )


# ── The Real File ─────────────────────────────────────────────────────────────

def test_the_shipped_definitions_load_through_the_index() -> None:
    # The whole of phase 1: the file was not named in the index, so
    # nothing parsed it and all 63 definitions on disk could say
    # anything at all.
    config = ICollectConfig.from_yaml(_SHIPPED)
    achievements = config.api.achievements

    assert achievements is not None
    assert len(achievements.definitions) == 63


def test_every_shipped_definition_names_an_implemented_method() -> None:
    config = ICollectConfig.from_yaml(_SHIPPED)
    achievements = config.api.achievements
    assert achievements is not None

    methods = {defn.trigger.method for defn in achievements.definitions}

    assert methods == {
        "count_stat",
        "seen_pokedex",
        "time_window",
        "account_anniversary",
        "day_streak",
        "repeated_draw",
        "earned_achievements",
    }


# ── The Trigger Union ─────────────────────────────────────────────────────────

def test_an_unknown_trigger_method_is_refused() -> None:
    # `owned_print` is one of the seven methods the old file named
    # with no code behind any of them.
    trigger = {"method": "owned_print", "print_id": "base1-4_1"}

    with pytest.raises(ValidationError, match="does not match any of"):
        AchievementDefinition.model_validate(_definition(trigger=trigger))


def test_a_field_belonging_to_another_method_is_refused() -> None:
    # `count_draws` took a `rarities` list that `count_stat` resolves
    # to a counter instead. A leftover would otherwise be ignored.
    trigger = {
        "method":     "count_stat",
        "stat":       "draws_common",
        "comparison": "gte",
        "target":     2500,
        "rarities":   ["tcg_common"],
    }

    with pytest.raises(ValidationError, match="Extra inputs"):
        CountStatTrigger.model_validate(trigger)


def test_a_counter_no_service_moves_is_refused() -> None:
    trigger = {
        "method":     "count_stat",
        "stat":       "draws_holographic",
        "comparison": "gte",
        "target":     10,
    }

    with pytest.raises(ValidationError):
        CountStatTrigger.model_validate(trigger)


def test_a_count_stat_without_a_target_is_refused() -> None:
    trigger = {
        "method":     "count_stat",
        "stat":       AchievementStat.DRAWS_TOTAL,
        "comparison": "gte",
    }

    with pytest.raises(ValidationError, match="target"):
        CountStatTrigger.model_validate(trigger)


# ── Pokédex Coverage ──────────────────────────────────────────────────────────

def test_a_range_becomes_the_numbers_it_covers() -> None:
    trigger = SeenPokedexTrigger.model_validate({
        "method":     "seen_pokedex",
        "comparison": "all",
        "range":      [1, 151],
    })

    assert trigger.numbers == frozenset(range(1, 152))


def test_writing_both_numbers_and_a_range_is_refused() -> None:
    with pytest.raises(ValidationError, match="never both"):
        SeenPokedexTrigger.model_validate({
            "method":     "seen_pokedex",
            "comparison": "all",
            "numbers":    [1, 4, 7],
            "range":      [1, 151],
        })


def test_writing_neither_numbers_nor_a_range_is_refused() -> None:
    with pytest.raises(ValidationError):
        SeenPokedexTrigger.model_validate({
            "method":     "seen_pokedex",
            "comparison": "all",
        })


def test_a_range_running_backwards_is_refused() -> None:
    with pytest.raises(ValidationError, match="running from 1 upwards"):
        SeenPokedexTrigger.model_validate({
            "method":     "seen_pokedex",
            "comparison": "all",
            "range":      [151, 1],
        })


def test_a_pokedex_number_below_one_is_refused() -> None:
    # `card_pokedex` constrains its own column the same way.
    with pytest.raises(ValidationError):
        SeenPokedexTrigger.model_validate({
            "method":     "seen_pokedex",
            "comparison": "all",
            "numbers":    [0, 25],
        })


# ── Definitions ───────────────────────────────────────────────────────────────

def test_a_misspelled_definition_field_is_refused() -> None:
    # Display metadata is optional, so a typo in one would otherwise
    # be dropped and the entry would render without it.
    with pytest.raises(ValidationError, match="Extra inputs"):
        AchievementDefinition.model_validate(_definition(groups="drawing"))


def test_a_difficulty_is_read_by_name() -> None:
    # The field is an `IntEnum`, so it would take `difficulty: 3`. The
    # file an operator edits writes the name instead.
    defn = AchievementDefinition.model_validate(_definition(difficulty="hard"))

    assert defn.difficulty is AchievementDifficulty.HARD


def test_a_definition_without_a_group_is_refused() -> None:
    # The page navigates by group, so an ungrouped entry would have no
    # option to sit under.
    fields = _definition()
    del fields["group"]

    with pytest.raises(ValidationError, match="group"):
        AchievementDefinition.model_validate(fields)


def test_a_definition_without_a_difficulty_is_refused() -> None:
    fields = _definition()
    del fields["difficulty"]

    with pytest.raises(ValidationError, match="difficulty"):
        AchievementDefinition.model_validate(fields)


def test_a_group_no_enum_member_names_is_refused() -> None:
    # `drawing` is what the file carried before the enum existed.
    with pytest.raises(ValidationError, match="group"):
        AchievementDefinition.model_validate(_definition(group="drawing"))


def test_two_definitions_sharing_an_id_are_refused() -> None:
    # An earned achievement is recorded under its id, so a duplicate
    # has two definitions resolving to one permanent row.
    definitions = [_definition(), _definition(name="Second")]

    with pytest.raises(ValidationError, match="Duplicate achievement id"):
        AchievementsAPIConfig.model_validate(
            {"definitions": definitions},
        )


def test_a_definition_pays_nothing_without_a_reward_block() -> None:
    defn = AchievementDefinition.model_validate(_definition())

    assert defn.reward is None


def test_a_reward_currency_of_zero_is_refused() -> None:
    reward = {"xp": 100, "currency": {"coin": 0}}

    with pytest.raises(ValidationError):
        AchievementDefinition.model_validate(_definition(reward=reward))


def test_no_definitions_at_all_is_a_valid_section() -> None:
    section = AchievementsAPIConfig.model_validate({})

    assert section.definitions == []


# ── Prerequisites ─────────────────────────────────────────────────────────────

def test_a_prerequisite_naming_another_definition_is_accepted() -> None:
    definitions = [
        _definition(),
        _definition(id="draw_two", requires="draw_one"),
    ]

    config = AchievementsAPIConfig.model_validate(
            {"definitions": definitions},
        )

    assert config.definitions[1].requires == "draw_one"


def test_a_prerequisite_naming_nothing_is_refused() -> None:
    # A prerequisite nothing defines can never be earned, so the
    # achievement behind it is silently unearnable.
    definitions = [_definition(requires="draw_zero")]

    with pytest.raises(ValidationError, match="must name a defined"):
        AchievementsAPIConfig.model_validate(
            {"definitions": definitions},
        )


def test_an_achievement_requiring_itself_is_refused() -> None:
    definitions = [_definition(requires="draw_one")]

    with pytest.raises(ValidationError, match="cannot require itself"):
        AchievementsAPIConfig.model_validate(
            {"definitions": definitions},
        )


def test_a_definition_requires_nothing_by_default() -> None:
    defn = AchievementDefinition.model_validate(_definition())

    assert defn.requires is None


# ── The Clock ─────────────────────────────────────────────────────────────────

def test_a_window_is_written_as_two_clock_times() -> None:
    trigger = TimeWindowTrigger.model_validate({
        "method": "time_window",
        "start":  "00:00",
        "end":    "00:01",
    })

    assert trigger.start == time(0, 0)
    assert trigger.end   == time(0, 1)


def test_a_window_starting_where_it_ends_is_refused() -> None:
    # Nothing falls inside it, so the definition could never fire.
    with pytest.raises(ValidationError, match="must differ"):
        TimeWindowTrigger.model_validate({
            "method": "time_window",
            "start":  "09:00",
            "end":    "09:00",
        })


def test_a_window_without_an_end_is_refused() -> None:
    with pytest.raises(ValidationError, match="end"):
        TimeWindowTrigger.model_validate({
            "method": "time_window",
            "start":  "00:00",
        })


def test_an_anniversary_takes_no_field_of_its_own() -> None:
    # Which day counts is the player's registration date, so a
    # definition writing a target is writing something unread.
    with pytest.raises(ValidationError, match="Extra inputs"):
        AccountAnniversaryTrigger.model_validate({
            "method": "account_anniversary",
            "target": 1,
        })


# ── Streaks And Repeats ───────────────────────────────────────────────────────

def test_a_day_streak_of_one_day_is_refused() -> None:
    # One day in a row is every draw, so the ladder would be earned by
    # the first one.
    with pytest.raises(ValidationError, match="target"):
        DayStreakTrigger.model_validate({
            "method": "day_streak",
            "target": 1,
        })


def test_a_repeat_window_of_no_draws_is_refused() -> None:
    with pytest.raises(ValidationError, match="window"):
        RepeatedDrawTrigger.model_validate({
            "method": "repeated_draw",
            "window": 0,
        })


# ── Capstones ─────────────────────────────────────────────────────────────────

def test_a_capstone_naming_other_definitions_is_accepted() -> None:
    capstone = {
        "method":     "earned_achievements",
        "comparison": "all",
        "ids":        ["draw_one"],
    }
    definitions = [
        _definition(),
        _definition(id="draw_all", trigger=capstone),
    ]

    config = AchievementsAPIConfig.model_validate(
        {"definitions": definitions},
    )

    assert config.definitions[1].trigger.ids == frozenset({"draw_one"})


def test_a_capstone_naming_nothing_is_refused() -> None:
    # The same silence an unknown prerequisite would be: a candidate
    # on every event that can never be satisfied.
    capstone = {
        "method":     "earned_achievements",
        "comparison": "all",
        "ids":        ["draw_zero"],
    }

    with pytest.raises(ValidationError, match="must name other defined"):
        AchievementsAPIConfig.model_validate({
            "definitions": [_definition(trigger=capstone)],
        })


def test_a_capstone_naming_itself_is_refused() -> None:
    # The earned set is read before the grant, so it could never hold
    # the achievement being judged.
    capstone = {
        "method":     "earned_achievements",
        "comparison": "all",
        "ids":        ["draw_one"],
    }

    with pytest.raises(ValidationError, match="must name other defined"):
        AchievementsAPIConfig.model_validate({
            "definitions": [_definition(trigger=capstone)],
        })


def test_a_capstone_over_no_ids_is_refused() -> None:
    with pytest.raises(ValidationError):
        EarnedAchievementsTrigger.model_validate({
            "method":     "earned_achievements",
            "comparison": "all",
            "ids":        [],
        })
