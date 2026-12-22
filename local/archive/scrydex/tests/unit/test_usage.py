"""Credit enforcement, offline and with no credentials.

Nothing here opens a socket, nothing here sleeps, and nothing here spends a
credit: the account endpoint is scripted through ``mock_api``, which sits
below the real transport, so every test exercises the real request path.

The recorded usage response is ``docs/json/usage.json``, inlined because
``docs/`` is not installed and CI has to be able to run this.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

import httpx
import pytest

from scrydex_v1 import errors
from scrydex_v1.cache import CacheConfig
from scrydex_v1.config import ScrydexConfig
from scrydex_v1.http import HTTPClient
from scrydex_v1.http import client as http_module
from scrydex_v1.http.client import USAGE_PATH
from scrydex_v1.usage import (
    CreditLimiter,
    Feature,
    Plan,
    Reservation,
    UsageInfo,
    UsageManager,
    UsageTracker,
)
from scrydex_v1.usage import manager as manager_module
from scrydex_v1.usage import tracker as tracker_module

pytestmark = pytest.mark.anyio

SENTINEL = "SENTINEL-KEY-DO-NOT-PRINT"
PERIOD = "2026-11-07T23:01:58.000Z"
NEXT_PERIOD = "2026-12-07T23:01:58.000Z"

RECORDED = {
    "data": {
        "total_credits_consumed": 2,
        "overage_credits_consumed": 0,
        "credits_remaining": 4998,
        "period_start": PERIOD,
        "period_end": NEXT_PERIOD,
        "daily_usage": [
            {"date": "2026-11-07", "credits_consumed": 2},
            {"date": "2026-11-09", "credits_consumed": 0},
        ],
    }
}


def usage_body(
    *, consumed: int = 2, remaining: int = 4998, period: str = PERIOD
) -> dict:
    """The recorded shape, with the three figures a test cares about."""
    return {
        "data": {
            "total_credits_consumed": consumed,
            "overage_credits_consumed": 0,
            "credits_remaining": remaining,
            "period_start": period,
            "period_end": NEXT_PERIOD,
            "daily_usage": [],
        }
    }


def config(**overrides) -> ScrydexConfig:
    overrides.setdefault("cache", False)
    return ScrydexConfig(api_key=SENTINEL, team_id="team-1", **overrides)


@pytest.fixture
def slept(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record what the transport would have slept, and never sleep."""
    delays: list[float] = []

    async def recorder(seconds: float) -> None:
        delays.append(seconds)

    monkeypatch.setattr(http_module, "sleep", recorder)
    return delays


def build(mock_api, *script, **overrides) -> tuple[UsageManager, httpx.MockTransport]:
    """A manager over the real transport over a scripted API."""
    if not script:
        script = (httpx.Response(200, json=RECORDED),)
    transport = mock_api(*script)
    settings = config(**overrides)
    return UsageManager(settings, HTTPClient(settings, transport=transport)), transport


# --- Phase 5.1: Plan, Feature -----------------------------------------------


def test_the_plan_table_is_usage_mds() -> None:
    assert Plan.STARTER.monthly_credits == 5_000
    assert Plan.GROWTH.monthly_credits == 50_000
    assert Plan.PROFESSIONAL.monthly_credits == 250_000
    assert Plan.STARTER.overage_rate == 0.006
    assert len(Plan) == 4


def test_enterprise_has_no_allowance_and_no_rate() -> None:
    # "1,000,000+" and "negotiated" are not numbers, which is what makes
    # max_credits mandatory there.
    assert Plan.ENTERPRISE.monthly_credits is None
    assert Plan.ENTERPRISE.overage_rate is None


@pytest.mark.parametrize(
    "feature, required",
    [
        (Feature.ALL_TCGS, Plan.STARTER),
        (Feature.RAW_PRICES, Plan.STARTER),
        (Feature.GRADED_PRICES, Plan.GROWTH),
        (Feature.POPULATION_REPORTS, Plan.GROWTH),
        (Feature.PRICE_TRENDS, Plan.GROWTH),
        (Feature.PRICE_HISTORY, Plan.GROWTH),
        (Feature.VISION, Plan.GROWTH),
    ],
)
def test_every_row_of_the_gating_table(feature: Feature, required: Plan) -> None:
    assert feature.required_plan is required
    assert Plan.STARTER.has(feature) is (required is Plan.STARTER)
    for plan in (Plan.GROWTH, Plan.PROFESSIONAL, Plan.ENTERPRISE):
        assert plan.has(feature)


def test_an_allowance_identifies_a_plan_or_identifies_nothing() -> None:
    assert Plan.from_allowance(5_000) is Plan.STARTER
    assert Plan.from_allowance(250_000) is Plan.PROFESSIONAL
    assert Plan.from_allowance(7_000) is None
    # Enterprise has no allowance to match, so it is never derived.
    assert Plan.from_allowance(1_000_000) is None


def test_a_plan_name_parses_case_insensitively() -> None:
    assert Plan.parse("STARTER") is Plan.STARTER
    assert Plan.parse(" growth ") is Plan.GROWTH
    assert Plan.parse(Plan.STARTER) is Plan.STARTER


def test_a_plan_that_is_not_a_plan_names_the_field() -> None:
    with pytest.raises(errors.ConfigError) as caught:
        Plan.parse("gold")
    assert caught.value.field == "plan"
    assert "starter" in str(caught.value)


# --- Phase 5.2: UsageInfo ----------------------------------------------------


def test_the_recorded_response_parses_and_implies_the_starter_allowance() -> None:
    info = UsageInfo.from_payload(RECORDED)
    assert info.total_credits_consumed == 2
    assert info.credits_remaining == 4998
    assert info.allowance == 5_000
    assert len(info.daily_usage) == 2
    assert Plan.from_allowance(info.allowance) is Plan.STARTER


def test_a_body_without_the_envelope_parses_too() -> None:
    info = UsageInfo.from_payload(RECORDED["data"])
    assert info.allowance == 5_000


def test_an_unreadable_body_raises_with_the_body_attached() -> None:
    body = {"data": {"total_credits_consumed": "two"}}
    with pytest.raises(errors.ModelValidationError) as caught:
        UsageInfo.from_payload(body)
    assert caught.value.raw_data == body
    assert caught.value.model is UsageInfo


def test_an_unknown_field_does_not_stop_the_read() -> None:
    body = {"data": {**RECORDED["data"], "something_new": 1}}
    assert UsageInfo.from_payload(body).allowance == 5_000


# --- Phase 5.3: the tracker and its ledger -----------------------------------


async def test_a_cache_hit_is_not_a_request() -> None:
    tracker = UsageTracker()
    tracker.record_request("pokemon/cards", 200, 0.1)
    tracker.record_cache_hit()
    tracker.record_cache_hit()
    tracker.record_cache_miss()
    assert tracker.requests == 1
    assert tracker.cache_hits == 2
    assert tracker.hit_rate == pytest.approx(2 / 3)


async def test_a_failed_attempt_is_a_request_that_did_not_succeed() -> None:
    tracker = UsageTracker()
    tracker.record_request("pokemon/cards", 404, 0.1)
    tracker.record_request("pokemon/cards", None, 0.2)  # never answered
    assert (tracker.requests, tracker.successful, tracker.failed) == (2, 0, 2)
    assert tracker.seconds_max == pytest.approx(0.2)


async def test_the_ledger_survives_a_restart(cache_db: Path) -> None:
    first = UsageTracker(cache_db)
    await first.begin_period(PERIOD)
    first.consumed = 137
    await first.save()
    await first.close()

    second = UsageTracker(cache_db)
    await second.begin_period(PERIOD)
    assert second.consumed == 137
    await second.close()


async def test_a_new_period_starts_at_zero_and_retires_the_old_row(
    cache_db: Path,
) -> None:
    tracker = UsageTracker(cache_db)
    await tracker.begin_period(PERIOD)
    tracker.consumed = 137
    await tracker.save()

    await tracker.begin_period(NEXT_PERIOD)
    assert tracker.consumed == 0
    await tracker.save()

    rows = await tracker._run("SELECT period_start FROM scrydex_usage_ledger")
    assert [row[0] for row in rows] == [NEXT_PERIOD]
    await tracker.close()


async def test_a_disabled_cache_leaves_the_ledger_in_memory(tmp_path: Path) -> None:
    tracker = UsageTracker(None)
    await tracker.begin_period(PERIOD)
    tracker.consumed = 9
    await tracker.save()
    await tracker.close()
    assert list(tmp_path.iterdir()) == []


async def test_the_ledger_is_closed_idempotently_and_refuses_afterwards(
    cache_db: Path,
) -> None:
    tracker = UsageTracker(cache_db)
    await tracker.begin_period(PERIOD)
    await tracker.close()
    await tracker.close()
    with pytest.raises(errors.CacheError):
        await tracker.save()


def test_the_report_is_the_documented_shape_and_names_no_credential() -> None:
    tracker = UsageTracker()
    for _ in range(850):
        tracker.record_request("pokemon/cards", 200, 0.01)
    for _ in range(300):
        tracker.record_request("pokemon/expansions", 200, 0.01)
    tracker.cache_hits, tracker.cache_misses = 900, 350
    tracker.consumed = 1150

    report = tracker.report(5_000)
    assert "Scrydex Usage Report" in report
    assert "Total API Requests:" in report and "1,150" in report
    assert "Pokemon:" in report
    assert "Cards:" in report and "850" in report
    assert "Cache Hit Rate:" in report and "72.00%" in report
    assert "Remaining:" in report and "3,850" in report
    assert SENTINEL not in report


def test_a_report_with_no_limit_says_so_rather_than_inventing_one() -> None:
    assert "none" in UsageTracker().report(None)


# --- Phase 5.4: the limiter --------------------------------------------------


async def test_a_reservation_covers_the_retry_budget() -> None:
    limiter = CreditLimiter(UsageTracker())
    held = await limiter.reserve(
        endpoint="pokemon/price_history", cost=3, attempts=4, limit=100
    )
    assert held.held == 12


async def test_an_unknown_cost_reserves_the_highest_known_cost() -> None:
    tracker = UsageTracker()
    limiter = CreditLimiter(tracker)
    held = await limiter.reserve(
        endpoint="pokemon/mystery", cost=None, attempts=1, limit=100
    )
    assert held.cost == 5
    assert tracker.reserved == 5


async def test_the_limit_error_carries_the_decision() -> None:
    tracker = UsageTracker()
    tracker.consumed = 4_998
    limiter = CreditLimiter(tracker)
    with pytest.raises(errors.UsageLimitError) as caught:
        await limiter.reserve(
            endpoint="pokemon/cards", cost=1, attempts=4, limit=5_000
        )
    assert (caught.value.limit, caught.value.consumed) == (5_000, 4_998)
    assert (caught.value.available, caught.value.cost) == (2, 4)


async def test_overage_makes_the_check_advisory() -> None:
    tracker = UsageTracker()
    tracker.consumed = 5_000
    limiter = CreditLimiter(tracker)
    held = await limiter.reserve(
        endpoint="pokemon/cards", cost=1, attempts=1, limit=5_000, allow_overage=True
    )
    assert held.held == 1


async def test_one_attempt_of_four_returns_the_other_three() -> None:
    tracker = UsageTracker()
    limiter = CreditLimiter(tracker)
    held = await limiter.reserve(
        endpoint="pokemon/cards", cost=1, attempts=4, limit=5_000
    )
    held.record_attempt("/pokemon/v1/cards/sv1-1", 200, 0.01)
    await limiter.reconcile(held)
    assert (tracker.consumed, tracker.reserved) == (1, 0)


async def test_a_failed_request_is_not_refunded() -> None:
    tracker = UsageTracker()
    limiter = CreditLimiter(tracker)
    held = await limiter.reserve(
        endpoint="pokemon/cards", cost=1, attempts=4, limit=5_000
    )
    for _ in range(4):
        held.record_attempt("/pokemon/v1/cards/sv1-1", 503, 0.01)
    await limiter.reconcile(held)
    assert (tracker.consumed, tracker.reserved) == (4, 0)


async def test_a_reservation_that_was_never_attempted_costs_nothing() -> None:
    tracker = UsageTracker()
    limiter = CreditLimiter(tracker)
    held = await limiter.reserve(
        endpoint="pokemon/cards", cost=1, attempts=4, limit=5_000
    )
    await limiter.reconcile(held)
    assert (tracker.consumed, tracker.reserved) == (0, 0)


async def test_reconciling_twice_does_not_hand_back_credits_twice() -> None:
    tracker = UsageTracker()
    limiter = CreditLimiter(tracker)
    held = await limiter.reserve(
        endpoint="pokemon/cards", cost=1, attempts=2, limit=10
    )
    held.record_attempt("/pokemon/v1/cards/sv1-1", 200, 0.01)
    await limiter.reconcile(held)
    await limiter.reconcile(held)
    assert (tracker.consumed, tracker.reserved) == (1, 0)


async def test_concurrent_reservations_cannot_overspend_the_budget() -> None:
    """The failure this stage exists to prevent, with no network."""
    tracker = UsageTracker()
    limiter = CreditLimiter(tracker)

    async def one() -> Reservation:
        return await limiter.reserve(
            endpoint="pokemon/cards", cost=1, attempts=1, limit=2
        )

    results = await asyncio.gather(*(one() for _ in range(10)), return_exceptions=True)
    granted = [r for r in results if isinstance(r, Reservation)]
    refused = [r for r in results if isinstance(r, errors.UsageLimitError)]
    assert len(granted) == 2
    assert len(refused) == 8
    assert tracker.reserved == 2


# --- Phase 5.5: the seam ------------------------------------------------------


class Recorder:
    """A reservation's instrumentation half, and nothing else."""

    def __init__(self) -> None:
        self.attempts: list[tuple[str, int | None, float]] = []

    def record_attempt(
        self, path: str, status_code: int | None, seconds: float
    ) -> None:
        self.attempts.append((path, status_code, seconds))


async def test_a_successful_request_reports_one_attempt(mock_api) -> None:
    recorder = Recorder()
    transport = mock_api(httpx.Response(200, json={"data": {}}))
    async with HTTPClient(config(), transport=transport) as client:
        await client.get("/pokemon/v1/cards/sv1-1", reservation=recorder)
    assert len(recorder.attempts) == 1
    path, status, seconds = recorder.attempts[0]
    assert (path, status) == ("/pokemon/v1/cards/sv1-1", 200)
    assert seconds >= 0.0


async def test_every_retry_is_reported(mock_api, slept) -> None:
    recorder = Recorder()
    transport = mock_api(httpx.Response(503))
    async with HTTPClient(config(), transport=transport) as client:
        with pytest.raises(errors.ServerError):
            await client.get("/pokemon/v1/cards/sv1-1", reservation=recorder)
    # 1 + max_retries attempts, and the reservation heard about every one.
    assert len(recorder.attempts) == 4 == len(transport.requests)
    assert {status for _, status, _ in recorder.attempts} == {503}


async def test_a_timeout_is_reported_with_no_status(mock_api, slept) -> None:
    recorder = Recorder()
    transport = mock_api(httpx.ReadTimeout("too slow"))
    async with HTTPClient(config(max_retries=1), transport=transport) as client:
        with pytest.raises(errors.TimeoutError):
            await client.get("/pokemon/v1/cards/sv1-1", reservation=recorder)
    assert [status for _, status, _ in recorder.attempts] == [None, None]


async def test_a_transport_with_no_reservation_is_unchanged(mock_api) -> None:
    transport = mock_api(httpx.Response(200, json={"ok": True}))
    async with HTTPClient(config(), transport=transport) as client:
        assert await client.get("/pokemon/v1/cards/sv1-1") == {"ok": True}


async def test_a_capped_transport_still_answers_the_usage_path(mock_api) -> None:
    """usage.md: the cap does not block the account endpoint, so enforcement
    can still see the account while everything else is refused."""
    capped = httpx.Response(
        403,
        json={
            "error": {
                "message": "Credit cap enforced.",
                "code": "CREDIT_CAP_HIT",
            }
        },
    )
    transport = mock_api(capped, httpx.Response(200, json=RECORDED))
    async with HTTPClient(config(), transport=transport) as client:
        with pytest.raises(errors.CreditCapError):
            await client.get("/pokemon/v1/cards/sv1-1")
        # Latched for every other path...
        with pytest.raises(errors.CreditCapError):
            await client.get("/pokemon/v1/cards/sv1-2")
        # ...and not for this one.
        assert await client.get(USAGE_PATH) == RECORDED
    assert len(transport.requests) == 2


# --- Phase 5.6: the manager ---------------------------------------------------


async def test_the_plan_is_derived_from_the_first_sync(mock_api) -> None:
    manager, transport = build(mock_api)
    assert manager.plan is None
    await manager.sync()
    assert manager.plan is Plan.STARTER
    assert manager.limit == 5_000
    assert len(transport.requests) == 1
    assert transport.requests[0].url.path == USAGE_PATH


async def test_an_unmatched_allowance_requires_max_credits(mock_api) -> None:
    manager, _ = build(mock_api, httpx.Response(200, json=usage_body(remaining=6_998)))
    with pytest.raises(errors.UsageError) as caught:
        await manager.reserve(endpoint="pokemon/cards", cost=1)
    assert manager.plan is None
    assert "max_credits" in str(caught.value)


async def test_an_unknown_plan_with_max_credits_enforces_but_does_not_gate(
    mock_api,
) -> None:
    manager, _ = build(
        mock_api,
        httpx.Response(200, json=usage_body(remaining=6_998)),
        max_credits=100,
    )
    # usage.md: an unknown plan gets credit enforcement and no gating.
    held = await manager.reserve(
        endpoint="pokemon/price_history", cost=3, feature=Feature.PRICE_HISTORY
    )
    assert held.held == 12
    assert manager.limit == 100


async def test_an_explicit_plan_overrides_the_derived_one(
    mock_api, caplog: pytest.LogCaptureFixture
) -> None:
    manager, _ = build(mock_api, plan="growth")
    with caplog.at_level(logging.WARNING, logger="scrydex.usage"):
        await manager.sync()
    assert manager.plan is Plan.GROWTH
    assert manager.limit == 50_000
    # Reported rather than silently resolved.
    assert "growth" in caplog.text and "starter" in caplog.text


async def test_a_client_at_its_limit_sends_nothing(mock_api) -> None:
    manager, transport = build(
        mock_api, httpx.Response(200, json=usage_body(consumed=4_999, remaining=1))
    )
    with pytest.raises(errors.UsageLimitError) as caught:
        await manager.reserve(endpoint="pokemon/cards", cost=1)
    assert caught.value.limit == 5_000
    assert caught.value.consumed == 4_999
    assert caught.value.available == 1
    assert caught.value.cost == 4  # 1 credit × 4 attempts
    # The usage read, and nothing else.
    assert len(transport.requests) == 1


async def test_a_locked_feature_sends_nothing(mock_api) -> None:
    manager, transport = build(
        mock_api,
        httpx.Response(200, json=RECORDED),
        # Anything after the usage read fails the test loudly.
        RuntimeError("the manager sent a request for a locked feature"),
    )
    with pytest.raises(errors.FeatureUnavailableError) as caught:
        await manager.reserve(
            endpoint="pokemon/price_history",
            cost=3,
            feature=Feature.PRICE_HISTORY,
        )
    assert caught.value.feature is Feature.PRICE_HISTORY
    assert caught.value.plan is Plan.STARTER
    assert caught.value.required_plan is Plan.GROWTH
    assert "price_history" in str(caught.value) and "growth" in str(caught.value)
    assert len(transport.requests) == 1


async def test_concurrent_requests_sync_once_and_cannot_overspend(mock_api) -> None:
    manager, transport = build(
        mock_api,
        httpx.Response(200, json=usage_body(consumed=4_998, remaining=2)),
        max_retries=0,
    )

    async def one():
        return await manager.reserve(endpoint="pokemon/cards", cost=1)

    results = await asyncio.gather(*(one() for _ in range(6)), return_exceptions=True)
    granted = [r for r in results if isinstance(r, Reservation)]
    assert len(granted) == 2
    assert manager.tracker.reserved == 2
    assert len(transport.requests) == 1


async def test_a_lower_server_figure_does_not_lower_the_known_count(
    mock_api,
) -> None:
    manager, _ = build(
        mock_api,
        httpx.Response(200, json=usage_body(consumed=10, remaining=4_990)),
        httpx.Response(200, json=usage_body(consumed=4, remaining=4_996)),
    )
    await manager.sync()
    assert manager.tracker.consumed == 10
    await manager.sync(force=True)
    assert manager.tracker.consumed == 10


async def test_a_higher_server_figure_is_drift_and_is_reported(
    mock_api, caplog: pytest.LogCaptureFixture
) -> None:
    manager, _ = build(
        mock_api, httpx.Response(200, json=usage_body(consumed=40, remaining=4_960))
    )
    with caplog.at_level(logging.WARNING, logger="scrydex.usage"):
        await manager.sync()
    assert manager.tracker.drift == 40
    assert "outside this runtime" in caplog.text


async def test_a_restart_resumes_from_the_ledger_not_the_stale_server(
    mock_api, cache_db: Path
) -> None:
    """The endpoint may lag thirty minutes. The ledger may not."""
    settings = {"cache": CacheConfig(path=cache_db), "max_retries": 0}
    stale = httpx.Response(200, json=usage_body(consumed=2, remaining=4_998))

    first, _ = build(mock_api, stale, **settings)
    for _ in range(50):
        held = await first.reserve(endpoint="pokemon/cards", cost=1)
        held.record_attempt("/pokemon/v1/cards/sv1-1", 200, 0.01)
        await first.reconcile(held)
    assert first.tracker.consumed == 52
    await first.close()

    second, _ = build(mock_api, stale, **settings)
    await second.sync()
    assert second.tracker.consumed == 52
    await second.close()


async def test_max_credits_lowers_the_limit_and_cannot_raise_it(mock_api) -> None:
    lower, _ = build(mock_api, max_credits=100)
    await lower.sync()
    assert lower.limit == 100

    higher, _ = build(mock_api, max_credits=50_000)
    await higher.sync()
    assert higher.limit == 5_000


async def test_usage_that_cannot_be_read_blocks_rather_than_allows(
    mock_api, slept
) -> None:
    manager, transport = build(mock_api, httpx.Response(500, json={"error": "down"}))
    with pytest.raises(errors.UsageError) as caught:
        await manager.reserve(endpoint="pokemon/cards", cost=1)
    assert not isinstance(caught.value, errors.UsageLimitError)
    assert "nothing was sent" in str(caught.value)


async def test_a_refresh_that_fails_leaves_the_local_ledger_in_charge(
    mock_api, slept, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    manager, _ = build(
        mock_api,
        httpx.Response(200, json=RECORDED),
        httpx.Response(500, json={"error": "down"}),
    )
    await manager.sync()
    moved = tracker_module.now() + manager_module.SYNC_INTERVAL + 1
    monkeypatch.setattr(manager_module, "now", lambda: moved)
    with caplog.at_level(logging.WARNING, logger="scrydex.usage"):
        info = await manager.sync()
    assert info.allowance == 5_000
    assert "using the local ledger" in caplog.text


async def test_a_fresh_sync_is_not_repeated(mock_api) -> None:
    manager, transport = build(mock_api)
    await manager.sync()
    await manager.sync()
    assert len(transport.requests) == 1


async def test_usage_always_reads_the_account(mock_api) -> None:
    manager, transport = build(mock_api)
    await manager.sync()
    info = await manager.usage()
    assert isinstance(info, UsageInfo)
    assert len(transport.requests) == 2


async def test_construction_performs_no_io(mock_api) -> None:
    manager, transport = build(mock_api)
    assert transport.requests == []
    assert manager.limit is None


async def test_a_bad_plan_argument_raises_where_the_client_is_built(
    mock_api,
) -> None:
    with pytest.raises(errors.ConfigError):
        build(mock_api, plan="gold")


async def test_the_report_reflects_what_the_manager_counted(mock_api) -> None:
    manager, _ = build(mock_api, max_retries=0)
    held = await manager.reserve(endpoint="pokemon/cards", cost=1)
    held.record_attempt("/pokemon/v1/cards/sv1-1", 200, 0.01)
    await manager.reconcile(held)
    manager.record_cache_hit()

    report = manager.usage_report()
    assert "Pokemon:" in report
    assert "Limit:" in report and "5,000" in report
    assert SENTINEL not in report


async def test_closing_is_idempotent_and_leaves_the_transport_alone(
    mock_api, cache_db: Path
) -> None:
    manager, transport = build(mock_api, cache=CacheConfig(path=cache_db))
    await manager.sync()
    await manager.close()
    await manager.close()
    assert len(transport.requests) == 1


# --- The strata ---------------------------------------------------------------


def test_usage_imports_nothing_above_the_runtime() -> None:
    """A route from ``usage/`` up into a domain or the surface would make the
    strata rule false, and it is cheap to add and expensive to find."""
    package = Path(__import__("scrydex").__file__).parent / "usage"
    forbidden = tuple(
        f"from ..{name}"
        for name in ("clients", "pokemon", "mtg", "models", "resources")
    )
    for module in package.glob("*.py"):
        text = module.read_text(encoding="utf-8")
        for line in text.splitlines():
            if not line.startswith(("import ", "from ")):
                continue
            assert not any(name in line for name in forbidden), f"{module.name}: {line}"
