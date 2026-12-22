"""The drift comparison, driven against doctored copies of a real entry.

Stage 9's fifth exit criterion: *a drift run reports additions and fails on
removals and type changes, demonstrated against a doctored corpus entry*.
This is that demonstration, and it costs nothing — which is the reason the
comparison is a function in ``tests/drift.py`` rather than something that
only happens inside a live request.

Every case starts from the committed ``cards/me2-125.json`` and changes one
thing, so what is being tested is a real response with a known difference
in it rather than two dictionaries somebody invented.
"""

from __future__ import annotations

import copy
from typing import Any

import pytest

import archive.tests.fixture_corpus as fixture_corpus
import archive.tests.drift as drift

CARD = fixture_corpus.comparable(
    fixture_corpus.read(
        fixture_corpus.RESPONSES / "pokemon/cards/me2-125.json"
    )["payload"]
)
PAGE = fixture_corpus.comparable(
    fixture_corpus.read(fixture_corpus.RESPONSES / "pokemon/expansions/_page-1.json")[
        "payload"
    ]
)


def doctored(**changes: Any) -> dict[str, Any]:
    """A copy of the card with top-level fields replaced or removed.

    A value of ``...`` removes the field, which is how a removal is
    expressed without a second helper.
    """
    copied = copy.deepcopy(CARD)
    for key, value in changes.items():
        if value is ...:
            copied.pop(key)
        else:
            copied[key] = value
    return copied


# --- nothing changed -------------------------------------------------------


def test_an_unchanged_response_is_no_drift() -> None:
    found = drift.compare(CARD, copy.deepcopy(CARD))
    assert not found
    assert found.report() == "no change"
    assert found.fatal == []


def test_the_cache_metadata_block_is_never_a_difference() -> None:
    """It carries a fresh timestamp on every response, so it has to go."""
    fresh = {
        "data": copy.deepcopy(CARD),
        "_cache_metadata": {"source": "api", "timestamp": "2026-11-12T05:38:07Z"},
    }
    assert not drift.compare(CARD, fixture_corpus.comparable(fresh))


# --- the two rows that fail ------------------------------------------------


def test_a_removed_field_fails() -> None:
    found = drift.compare(CARD, doctored(rarity=...))
    assert [str(difference) for difference in found.removed] == [
        "rarity: gone from the response"
    ]
    assert found.fatal
    assert found.reportable == []


def test_a_removed_nested_field_fails_and_names_its_path() -> None:
    nested = copy.deepcopy(CARD)
    del nested["expansion"]["name"]
    found = drift.compare(CARD, nested)
    assert [difference.path for difference in found.removed] == ["expansion.name"]
    assert found.fatal


def test_a_changed_type_fails() -> None:
    found = drift.compare(CARD, doctored(hp=360))
    assert [str(difference) for difference in found.retyped] == [
        "hp: was string, is now number"
    ]
    assert found.fatal


def test_a_field_that_starts_arriving_null_is_a_type_change() -> None:
    """Null is its own kind: a model with a required field would break."""
    found = drift.compare(CARD, doctored(name=None))
    assert [difference.path for difference in found.retyped] == ["name"]
    assert found.fatal


def test_an_int_that_becomes_a_float_is_not_a_type_change() -> None:
    """A price that comes back whole is not the API changing its schema."""
    assert not drift.compare({"price": 5}, {"price": 5.0}).fatal


# --- the three rows that report --------------------------------------------


def test_a_new_field_reports_and_does_not_fail() -> None:
    found = drift.compare(CARD, doctored(holofoil_pattern="cosmos"))
    assert [str(difference) for difference in found.added] == [
        "holofoil_pattern: new, holding string"
    ]
    assert found.fatal == []
    assert found


def test_a_new_enum_value_reports_and_does_not_fail() -> None:
    """Library work — add the member — not a release-stopping failure."""
    found = drift.compare(CARD, doctored(rarity="Cosmic Secret Rare"))
    assert [str(difference) for difference in found.values] == [
        "rarity: was 'Special Illustration Rare', is now 'Cosmic Secret Rare'"
    ]
    assert found.fatal == []


def test_new_records_in_a_page_report_and_do_not_fail() -> None:
    """The "new expansion or new cards" row, on a real page of 100."""
    grown = copy.deepcopy(PAGE)
    grown["data"].append({**copy.deepcopy(PAGE["data"][0]), "id": "sv99"})
    grown["total_count"] = PAGE["total_count"] + 1
    found = drift.compare(PAGE, grown)
    assert found.fatal == []
    assert any("sv99" in str(difference) for difference in found.counts)
    assert any(difference.path == "total_count" for difference in found.values)


def test_a_reordered_page_is_not_a_difference() -> None:
    """Records match by id, so a page served in another order is no news.

    Without this the API returning page one shuffled would read as every
    field of every record changing at once, and the run would be useless.
    """
    shuffled = copy.deepcopy(PAGE)
    shuffled["data"] = list(reversed(shuffled["data"]))
    assert not drift.compare(PAGE, shuffled)


def test_a_record_that_stopped_being_returned_reports_and_does_not_fail() -> None:
    """A delisted card is data changing. Only a field can break a model."""
    shrunk = copy.deepcopy(PAGE)
    dropped = shrunk["data"].pop()["id"]
    found = drift.compare(PAGE, shrunk)
    assert found.fatal == []
    assert any(dropped in str(difference) for difference in found.counts)


def test_a_field_removed_from_one_record_of_a_page_still_fails() -> None:
    """The reason records are compared at all and not only counted."""
    broken = copy.deepcopy(PAGE)
    identifier = broken["data"][3]["id"]
    del broken["data"][3]["name"]
    found = drift.compare(PAGE, broken)
    assert [difference.path for difference in found.removed] == [
        f"data[{identifier}].name"
    ]
    assert found.fatal


# --- the report and the canary set -----------------------------------------


def test_the_report_separates_the_failures_from_the_findings() -> None:
    found = drift.compare(CARD, doctored(rarity=..., holofoil_pattern="cosmos"))
    report = found.report()
    assert "FAIL  field removed: rarity" in report
    assert "new field: holofoil_pattern" in report


def test_every_canary_row_of_testing_md_is_present() -> None:
    names = [canary.name for canary in drift.canaries()]
    assert names == [
        "one card",
        "one sealed product",
        "the newest expansion",
        "cards page one",
        "expansions page one",
        "the usage endpoint",
    ]


def test_the_usage_canary_is_free_and_the_run_is_priced() -> None:
    """testing.md gives drift 50 credits; the set has to fit in it by a lot."""
    by_name = {canary.name: canary for canary in drift.canaries()}
    assert by_name["the usage endpoint"].credits == 0
    assert drift.price() == 5


def test_the_newest_expansion_is_read_from_the_corpus_not_named_here() -> None:
    """So a set release does not need an edit to this file to be covered."""
    found = drift.newest_expansion()
    assert found is not None
    identifier, page = found
    assert page.startswith("pokemon/expansions/_page-")
    releases = {
        record["id"]: record.get("release_date") or ""
        for _, entry in fixture_corpus.entries("pokemon")
        for record in entry["payload"].get("data", [])
        if isinstance(record, dict) and "release_date" in record
    }
    assert releases[identifier] == max(releases.values())


@pytest.mark.parametrize("canary", drift.canaries(), ids=lambda c: c.name)
def test_every_canary_with_an_entry_can_find_it(canary: drift.Canary) -> None:
    """A canary pointing at a corpus file that moved is found here, free."""
    if canary.entry is None:
        return
    assert fixture_corpus.comparable(canary.expected()) is not None
