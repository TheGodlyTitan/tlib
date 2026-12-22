"""The only reason to spend credits on testing.

    pytest -m drift --live --credits 50

**Read the credit cap on the Scrydex website first.** Under an active cap
every request here returns `CREDIT_CAP_HIT` and the run proves nothing.

The set prices at **5 credits** — `python tests/drift.py` lists it — and
testing.md budgets 50, so there is room for the set to grow with the domain.

A drift test is a `live` test as well, and carries both markers. The network
block lets a request through on one condition, and that condition is the
`live` marker plus `--live`; a test marked `drift` alone would be blocked
whatever flags it was given. `drift` selects within the live tier rather
than sitting beside it.

What this file does *not* do is decide what a difference means. That is
`tests/drift.py`, which costs nothing to run and is driven against
doctored copies of a real corpus entry by `tests/unit/test_drift.py` — so
the half of the run that judges is proven before the half that pays.

Two things testing.md describes and this deliberately leaves to a person:

- **Re-dating a verified entry.** "Nothing changed → pass, and record the
  date on the corpus entries" is a write to tracked files, and a test that
  leaves a dirty tree behind is a test nobody trusts. The run reports;
  `scripts/corpus.py` and the owner record.
- **Adding what it found.** A new enum member or a new field is work to
  schedule, which is the whole point of reporting rather than failing.

Run it monthly, and after a set release — the event most likely to
introduce enum members.
"""

from __future__ import annotations

import warnings
from typing import Any

import pytest

import archive.tests.fixture_corpus as fixture_corpus
import archive.tests.drift as drift

pytestmark = pytest.mark.anyio

CANARIES = [
    pytest.param(
        canary,
        marks=[pytest.mark.live(credits=canary.credits), pytest.mark.drift],
        id=canary.name.replace(" ", "-"),
    )
    for canary in drift.canaries()
]


@pytest.mark.parametrize("canary", CANARIES)
async def test_the_api_has_not_changed_under_us(
    canary: drift.Canary, live_client: Any
) -> None:
    """One canary, re-fetched and compared. The last row of the gate.

    The request goes through the client's transport rather than through a
    resource, because drift needs the payload *before* a model has seen
    it: a response the models reject is the most valuable thing this run
    can find, and `Resource.get` would raise on it instead of reporting it.
    """
    fresh = await live_client._http.get(canary.endpoint, params=canary.params)
    assert fresh, f"{canary.name}: the response was empty"

    if canary.entry is None:
        # The usage endpoint has no corpus entry: its shape is asserted
        # against what enforcement reads out of it, which is the reason it
        # is a canary at all.
        body = fresh.get("data", fresh)
        missing = {
            "total_credits_consumed",
            "credits_remaining",
            "period_start",
            "period_end",
        } - set(body)
        assert not missing, f"the usage endpoint no longer carries {missing}"
        return

    found = drift.compare(
        fixture_corpus.comparable(canary.expected()), fixture_corpus.comparable(fresh)
    )
    if found.reportable:
        warnings.warn(
            f"drift in {canary.name} ({canary.covers}):\n{found.report()}",
            UserWarning,
            stacklevel=1,
        )
    assert not found.fatal, (
        f"{canary.name}: the API removed or retyped a field, and a model is "
        f"about to break.\n{found.report()}"
    )
