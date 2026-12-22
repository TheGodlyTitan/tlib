"""The capture scripts' offline logic. No network, no credentials, no credits.

What is worth a test here is the arithmetic that decides whether a sweep
runs at all, and the two rules that stop it paying twice: the corpus path a
request maps to, and the refusal when a run does not fit the budget.
``capture()`` itself is not tested — it is a request, and only the owner
sends one.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"

# .gitignore excludes scripts/, so a clone has the corpus these scripts
# wrote and not the scripts themselves, and CI has to collect regardless.
# Skipped rather than deleted: the logic is worth testing wherever the
# scripts exist, which is the maintainer's working tree. See Open
# Question 27 — if scripts/ starts shipping, this guard becomes dead.
if not SCRIPTS.is_dir():
    pytest.skip(
        "scripts/ is not in this checkout; .gitignore excludes it",
        allow_module_level=True,
    )
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import capture  # noqa: E402
import corpus  # noqa: E402
import scripts.harvest_enums as harvest_enums  # noqa: E402


def arguments(**overrides: object) -> argparse.Namespace:
    defaults = dict(
        domain="pokemon",
        resource="cards",
        ids=None,
        pages=None,
        expansion=None,
        page_size=100,
        language="en",
        max_credits=None,
        dry_run=False,
        refetch=False,
        yes=False,
    )
    return argparse.Namespace(**{**defaults, **overrides})


def test_every_command_line_in_the_docstring_parses() -> None:
    for line in capture.__doc__.splitlines():
        if "capture.py" not in line:
            continue
        argv = line.split("capture.py", 1)[1].split()
        assert capture.parse(argv).domain == "pokemon"


def test_a_run_with_nothing_to_capture_is_rejected() -> None:
    with pytest.raises(SystemExit):
        capture.parse(["pokemon", "cards"])
    with pytest.raises(SystemExit):
        capture.parse(["pokemon", "cards", "--pages", "1", "--page-size", "500"])


def test_pages_become_one_request_each() -> None:
    requests = capture.plan(arguments(pages="3"))
    assert [request.params["page"] for request in requests] == [1, 2, 3]
    assert sum(request.cost for request in requests) == 3


def test_all_starts_with_one_page_and_prices_the_rest_later() -> None:
    # The whole point of --pages all: one credit buys total_count.
    assert len(capture.plan(arguments(pages="all"))) == 1


def test_ids_and_an_expansion_name_their_own_endpoints() -> None:
    by_id = capture.plan(arguments(ids=["sv1-1"]))[0]
    assert by_id.url("en") == "/pokemon/v1/en/cards/sv1-1"
    assert by_id.path().as_posix().endswith("responses/pokemon/cards/sv1-1.json")

    page = capture.plan(arguments(pages="1", expansion="sv1"))[0]
    assert page.url(None) == "/pokemon/v1/expansions/sv1/cards"
    # A sub-collection page must not collide with the collection's own.
    assert page.path() != capture.plan(arguments(pages="1"))[0].path()


def test_the_breadth_first_run_is_one_page_per_captured_expansion() -> None:
    requests = capture.plan(arguments(expansion="all"))
    assert len(requests) == len(capture.expansion_ids("pokemon")) > 100
    assert all(request.params == {"page": 1, "page_size": 100} for request in requests)
    assert all(request.resource.endswith("/cards") for request in requests)


def test_the_breadth_first_run_needs_the_expansions_first(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # It cannot be planned before the expansion list has been captured.
    monkeypatch.setattr(corpus, "RESPONSES", tmp_path)
    with pytest.raises(SystemExit, match="no expansions in the corpus"):
        capture.plan(arguments(expansion="all"))


def test_price_history_costs_three_and_is_gated() -> None:
    request = capture.Request("pokemon", "cards/sv1-1/price_history")
    assert request.cost == 3
    assert capture.GATED[request.kind] is not None


def test_a_run_that_does_not_fit_is_refused_before_anything_is_sent() -> None:
    requests = capture.plan(arguments(pages="10"))
    assert capture.price(requests, 10, "fits") == 10
    with pytest.raises(SystemExit, match="needs 10 credits and 9 are available"):
        capture.price(requests, 9, "does not fit")


def test_validation_failures_are_recorded_not_raised() -> None:
    report = capture.Report()
    capture.validate(
        capture.Request("pokemon", "cards"),
        {"data": [{"id": "sv1-1"}]},  # a card with nothing else in it
        report,
    )
    assert len(report.failures) == 1
    assert "sv1-1" in report.failures[0]


def test_the_committed_corpus_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "cards" / "sv1-1.json"
    corpus.write(
        path,
        endpoint="/pokemon/v1/en/cards/sv1-1",
        params={"language": "en"},
        status=200,
        payload={"data": {"id": "sv1-1"}},
    )
    entry = corpus.read(path)
    assert entry["endpoint"] == "/pokemon/v1/en/cards/sv1-1"
    assert entry["captured"] and entry["status"] == 200
    assert entry["payload"] == {"data": {"id": "sv1-1"}}


def test_the_harvester_reads_the_corpus_and_finds_no_missing_members(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The gate stage 7 closes on: a missing member is a corpus value no enum
    # holds. Unseen members are explained where they are declared.
    assert harvest_enums.harvest("pokemon") == 0
    assert "record(s) in the pokemon corpus" in capsys.readouterr().out


def test_every_captured_record_validates() -> None:
    """The other half of that gate, from the models' side.

    A strict enum missing a member, or a field whose real shape is not what
    the model says, fails here against every response the sweep bought.
    testing.md's replay tier formalises this in stage 9; until then this is
    the check that the corpus and the models agree.
    """
    from scrydex_v1.pokemon import PokemonCard, PokemonExpansion

    cards = expansions = 0
    for record in corpus.records("pokemon"):
        if not isinstance(record, dict):
            continue
        if "supertype" in record:
            cards += 1
            PokemonCard.model_validate(record)
        elif "total" in record and "id" in record:
            expansions += 1
            PokemonExpansion.model_validate(record)
    assert cards > 15_000, cards
    assert expansions > 100, expansions


def test_a_dotted_path_descends_into_lists() -> None:
    record = {"attacks": [{"cost": ["Fire", "Colorless"]}, {"cost": ["Water"]}]}
    assert sorted(harvest_enums.pluck(record, "attacks[].cost[]")) == [
        "Colorless",
        "Fire",
        "Water",
    ]
    assert list(harvest_enums.pluck({}, "attacks[].cost[]")) == []
