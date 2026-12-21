from __future__ import annotations

from datetime import (
    datetime,
    UTC,
)

from lib.enums import (
    AchievementStat,
    CardRarity,
)

from api.achievements import AchievementEvent

from .conftest import (
    seen_pokedex,
    count_stat,
    triggered,
    index_of,
)


DRAWS_TOTAL     = AchievementStat.DRAWS_TOTAL
DRAWS_RARE      = AchievementStat.DRAWS_RARE
DRAWS_DUPLICATE = AchievementStat.DRAWS_DUPLICATE
RARE_STREAK     = AchievementStat.DRAWS_RARE_STREAK

AT = datetime(2026, 10, 17, 12, 0, tzinfo=UTC)
"""A time of day inside nothing, for an event that is not about one."""


def drawn(rarity, pokedex=(), *, duplicate=False) -> AchievementEvent:
    """The event a draw of this rarity raises, with the rest filled in."""
    return AchievementEvent.for_draw(
        rarity,
        pokedex,
        card_id   = "base1-4",
        at        = AT,
        duplicate = duplicate,
    )


def ids(definitions) -> list[str]:
    """The ids of what an index answered with, in the order it gave."""
    return [definition.id for definition in definitions]


# ── Narrowing By Event ────────────────────────────────────────────────────────

def test_an_event_answers_with_only_what_it_could_have_advanced() -> None:
    # The whole point of the index: a draw does not evaluate every
    # definition, it evaluates the ones reading what the draw moved.
    index = index_of(
        count_stat("total", "draws_total", 10),
        count_stat("common", "draws_common", 10),
        seen_pokedex("pikachu", [25]),
        seen_pokedex("arceus", [493]),
    )

    event = AchievementEvent(
        stats   = frozenset({DRAWS_TOTAL}),
        numbers = frozenset({25}),
    )

    assert ids(index.candidates(event, earned=set())) == ["total", "pikachu"]


def test_an_event_that_touches_nothing_answers_with_nothing() -> None:
    index = index_of(count_stat("total", "draws_total", 10))

    assert index.candidates(AchievementEvent(), earned=set()) == []


def test_candidates_come_back_in_file_order() -> None:
    # A ladder is evaluated from its lowest tier upwards, so the order
    # the file wrote cannot be the order the event's keys happened to
    # be iterated in.
    index = index_of(
        count_stat("tier_1", "draws_total", 1),
        seen_pokedex("pikachu", [25]),
        count_stat("tier_2", "draws_total", 2),
    )

    event = AchievementEvent(
        stats   = frozenset({DRAWS_TOTAL}),
        numbers = frozenset({25}),
    )

    assert ids(index.candidates(event, earned=set())) == [
        "tier_1", "pikachu", "tier_2",
    ]


def test_a_definition_reached_through_two_numbers_appears_once() -> None:
    # Reached twice and granted twice is the failure this guards: the
    # match set is keyed by id rather than appended to.
    index = index_of(seen_pokedex("birds", [144, 145, 146]))

    event = AchievementEvent(numbers=frozenset({144, 146}))

    assert ids(index.candidates(event, earned=set())) == ["birds"]


# ── Narrowing By What Is Held ─────────────────────────────────────────────────

def test_an_earned_achievement_is_not_a_candidate_again() -> None:
    index = index_of(
        count_stat("tier_1", "draws_total", 1),
        count_stat("tier_2", "draws_total", 2),
    )

    event = AchievementEvent(stats=frozenset({DRAWS_TOTAL}))

    assert ids(index.candidates(event, earned={"tier_1"})) == ["tier_2"]


def test_an_unearned_prerequisite_withholds_the_candidate() -> None:
    index = index_of(
        count_stat("tier_1", "draws_total", 1),
        count_stat("tier_2", "draws_total", 2, requires="tier_1"),
    )

    event = AchievementEvent(stats=frozenset({DRAWS_TOTAL}))

    assert ids(index.candidates(event, earned=set())) == ["tier_1"]


def test_an_earned_prerequisite_releases_the_candidate() -> None:
    index = index_of(
        count_stat("tier_1", "draws_total", 1),
        count_stat("tier_2", "draws_total", 2, requires="tier_1"),
    )

    event = AchievementEvent(stats=frozenset({DRAWS_TOTAL}))

    assert ids(index.candidates(event, earned={"tier_1"})) == ["tier_2"]


# ── Lookups ───────────────────────────────────────────────────────────────────

def test_definitions_are_kept_in_file_order() -> None:
    index = index_of(
        count_stat("second", "draws_total", 2),
        count_stat("first", "draws_total", 1),
    )

    assert ids(index.definitions) == ["second", "first"]


def test_an_id_the_file_no_longer_carries_reads_as_none() -> None:
    # A player holds rows for withdrawn ids, and the page looks each
    # one up. None is the answer, not an error.
    index = index_of(count_stat("total", "draws_total", 1))

    assert index.get("total") is not None
    assert index.get("retired") is None


# ── The Draw Event ────────────────────────────────────────────────────────────

def test_a_draw_names_the_total_and_its_rarity_bucket() -> None:
    event = drawn(CardRarity.TCG_RARE, [25, 26])

    assert DRAWS_TOTAL in event.stats
    assert DRAWS_RARE  in event.stats
    assert event.numbers == {25, 26}


def test_a_draw_of_an_unbucketed_rarity_names_no_bucket() -> None:
    # A holo is in none of the three buckets, so no bucket may be
    # evaluated. It is still rare or better, so the streak runs on.
    event = drawn(CardRarity.TCG_RARE_HOLO)

    assert event.stats == {DRAWS_TOTAL, RARE_STREAK}


def test_a_rare_or_better_draw_names_the_streak() -> None:
    assert RARE_STREAK in drawn(CardRarity.TCG_RARE).stats


def test_a_draw_under_rare_names_no_streak() -> None:
    # The counter is reset by the bump this draw makes, so naming it
    # here would offer the ladder a candidate at zero.
    assert RARE_STREAK not in drawn(CardRarity.TCG_COMMON).stats


def test_a_duplicate_draw_names_the_duplicate_counter() -> None:
    event = drawn(CardRarity.TCG_COMMON, duplicate=True)

    assert DRAWS_DUPLICATE in event.stats


def test_a_draw_of_an_unheld_print_names_no_duplicate() -> None:
    event = drawn(CardRarity.TCG_COMMON)

    assert DRAWS_DUPLICATE not in event.stats


def test_a_draw_carries_its_card_and_its_time() -> None:
    event = drawn(CardRarity.TCG_COMMON)

    assert event.card_id == "base1-4"
    assert event.at      == AT


# ── Judging The Action ────────────────────────────────────────────────────────

ANNIVERSARY = {"method": "account_anniversary"}
"""A trigger with nothing an event could be keyed by."""


def test_a_trigger_judging_the_action_is_offered_on_any_event() -> None:
    # It reads neither a counter nor a number, so no key of the index
    # reaches it and the bucket is what offers it.
    index = index_of(triggered("anniversary", ANNIVERSARY))

    event = AchievementEvent(stats=frozenset({DRAWS_TOTAL}))

    assert ids(index.candidates(event, earned=set())) == ["anniversary"]


def test_a_trigger_judging_the_action_wants_an_event_that_happened() -> None:
    index = index_of(triggered("anniversary", ANNIVERSARY))

    assert index.candidates(AchievementEvent(), earned=set()) == []


def test_a_trigger_judging_the_action_stops_once_it_is_earned() -> None:
    index = index_of(triggered("anniversary", ANNIVERSARY))

    event = AchievementEvent(stats=frozenset({DRAWS_TOTAL}))

    assert index.candidates(event, earned={"anniversary"}) == []


def test_an_event_naming_only_a_card_still_happened() -> None:
    # A repeat is judged on the card alone, so an event carrying one
    # and nothing else is an action.
    index = index_of(triggered("deja_vu", {
        "method": "repeated_draw",
        "window": 100,
    }))

    event = AchievementEvent(card_id="base1-4")

    assert ids(index.candidates(event, earned=set())) == ["deja_vu"]
