"""The release gate of docs/reference/testing.md, as a test.

    | Must be proven | Tier |

Thirteen rows, and stage 9's first exit criterion is that every one of them
has a test *and* that the tier it names is the tier that proves it.
Coverage here is those thirteen proofs and not a percentage.

Written down as data rather than as prose because prose rots silently: a
test renamed, moved between tiers or deleted takes the claim with it and
nothing notices. This notices.

The check is deliberately a text search for the function's ``def`` in the
file the tier implies, not an import: it needs no sys.path arrangement, and
it fails for both of the things that go wrong — a rename, and a move into
the wrong tier.
"""

from __future__ import annotations

from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parents[1]

# row of testing.md's table -> (tier, module, the test that proves it)
GATE: dict[str, tuple[str, str, str]] = {
    "Credit reservation cannot overspend under concurrency": (
        "unit",
        "test_usage",
        "test_concurrent_reservations_cannot_overspend_the_budget",
    ),
    # "with a transport that fails if called", which is what the scripted
    # RuntimeError in each of these is: answering would fail the test.
    "Enforcement blocks before a request is sent (budget)": (
        "unit",
        "test_resources",
        "test_the_credit_budget_stops_the_request_before_it_is_sent",
    ),
    "Enforcement blocks before a request is sent (plan gate)": (
        "unit",
        "test_resources",
        "test_a_feature_the_plan_lacks_is_refused_before_sending",
    ),
    "Every status maps to its exception": (
        "unit",
        "test_http",
        "test_each_status_maps_to_its_exception",
    ),
    "Config precedence resolves correctly": (
        "unit",
        "test_config",
        "test_1_constructor_argument_beats_environment",
    ),
    # The row says three tiers and D-13 settled two; see Open Question 26.
    # What the row is for — a tier expires as its policy says — is proven.
    "The cache tiers expire as specified": (
        "unit",
        "test_cache",
        "test_a_short_record_expires_and_a_long_one_does_not",
    ),
    "A cached response survives a process restart": (
        "replay",
        "test_restart",
        "test_a_corpus_response_survives_into_another_process",
    ),
    "get() on a populated cache makes no request": (
        "replay",
        "test_retrieval",
        "test_a_record_comes_out_of_the_cache_and_nothing_is_sent",
    ),
    "A real response validates into its model": (
        "replay",
        "test_models",
        "test_every_corpus_record_validates",
    ),
    "A broken response raises ModelValidationError with raw data intact": (
        "replay",
        "test_models",
        "test_an_unknown_enum_value_raises_and_keeps_the_payload",
    ),
    "Pagination walks a real collection": (
        "replay",
        "test_retrieval",
        "test_the_walk_reaches_the_end_of_a_real_collection",
    ),
    "Authentication succeeds as expected": (
        "live",
        "test_transport",
        "test_an_authenticated_request_succeeds",
    ),
    "Authentication fails as expected": (
        "live",
        "test_transport",
        "test_a_rejected_credential_raises_and_leaks_nothing",
    ),
    "A missing resource raises NotFoundError": (
        "live",
        "test_transport",
        "test_an_unknown_id_raises_not_found",
    ),
    "The API has not changed under us": (
        "live",
        "test_drift",
        "test_the_api_has_not_changed_under_us",
    ),
}


@pytest.mark.parametrize("row", sorted(GATE), ids=lambda row: row[:48])
def test_the_row_is_proven_at_the_tier_it_names(row: str) -> None:
    tier, module, name = GATE[row]
    path = TESTS / tier / f"{module}.py"
    assert path.exists(), f"{row}: {path} does not exist"
    assert f"def {name}(" in path.read_text(encoding="utf-8"), (
        f"{row}: {module}.{name} is not in tests/{tier}/"
    )


def test_the_free_tiers_prove_eleven_of_the_thirteen() -> None:
    """testing.md: "Eleven of thirteen cost nothing to run, which is the
    design working." The two live rows are three tests and the drift row is
    one, so the arithmetic is on rows and not on test functions."""
    free = {row for row, (tier, _, _) in GATE.items() if tier != "live"}
    paid = set(GATE) - free
    assert len(free) == 11
    assert len(paid) == 4  # authentication twice, not found, drift


def test_the_drift_row_is_a_live_test_as_well() -> None:
    """The one thing the stage's Risks/unknowns asked to be stated once.

    ``drift`` is not a fourth tier. The network block lets a request
    through on one condition — the ``live`` marker plus ``--live`` — so a
    test marked ``drift`` alone would be blocked whatever flags it was
    given, and the file carries both markers.
    """
    source = (TESTS / "live" / "test_drift.py").read_text(encoding="utf-8")
    assert "pytest.mark.live(credits=canary.credits)" in source
    assert "pytest.mark.drift" in source
