"""Offline tests of request counts and retry delays.

Notes
-----
``docs/http.md`` lists the transport's retry rules.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta
import email.utils
import logging

import httpx
import pytest

from scrydex.errors import (
    AuthenticationError,
    AuthorizationError,
    RateLimitError,
    CreditCapError,
    NotFoundError,
    ServerError,
    APIError,
)
from scrydex.config import ScrydexConfig
from scrydex.api import (
    ScrydexHTTP,
    USAGE_PATH,
)
from scrydex.api import http as transport_module
from scrydex.utils import utcnow

if TYPE_CHECKING:
    from typing import Any


PATH = "/pokemon/v1/cards/me1-1"

SENTINEL = "SENTINEL-KEY-DO-NOT-PRINT"

CAPPED    = {
    "error": {"message": "Credit cap enforced.", "code": "CREDIT_CAP_HIT"},
}
NOT_FOUND = {"error": "Card not found"}


class Scripted:
    """A request recorder that repeats its final scripted answer."""

    def __init__(self, *answers: httpx.Response | BaseException) -> None:
        self.answers = list(answers)
        self.requests: list[httpx.Request] = []

    @property
    def transport(self) -> httpx.MockTransport:
        """Return a mock transport using this script."""
        return httpx.MockTransport(self)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        """Record the request and dispatch the next scripted answer."""
        self.requests.append(request)
        answer = self.answers[min(len(self.requests), len(self.answers)) - 1]
        if isinstance(answer, BaseException):
            raise answer
        return answer


def config(**overrides: Any) -> ScrydexConfig:
    """Build a configuration with HTTP overrides and storage disabled."""
    return ScrydexConfig(
        api_key = SENTINEL,
        team_id = "team-1",
        storage = {"enabled": False},
        http    = overrides,
    )


def http(
    *answers:    httpx.Response | BaseException,
    **overrides: Any,
) -> tuple[ScrydexHTTP, Scripted]:
    """Build a client and return its script for request inspection."""
    scripted = Scripted(*answers)
    return (
        ScrydexHTTP(config(**overrides), transport=scripted.transport),
        scripted,
    )


@pytest.fixture(autouse=True)
def slept(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record retry delays in seconds without sleeping."""
    delays: list[float] = []

    async def recorder(seconds: float) -> None:
        """Record the requested delay in seconds."""
        delays.append(seconds)

    monkeypatch.setattr(transport_module, "sleep", recorder)
    return delays


# ── Requests ─────────────────────────────────────────────────────────────────

async def test_construction_sends_nothing():
    """Verify that construction makes no request."""
    _, scripted = http(httpx.Response(200, json={"data": {}}))
    assert scripted.requests == []


async def test_the_three_headers_and_no_fourth():
    """Check the exact set of SDK headers."""
    client, scripted = http(httpx.Response(200, json={"data": {}}))
    await client.get(PATH)
    await client.aclose()

    headers = scripted.requests[0].headers
    assert headers["X-Api-Key"] == SENTINEL
    assert headers["X-Team-ID"] == "team-1"
    assert headers["Accept"] == "application/json"
    assert [name for name in headers if name.lower().startswith("x-")] == [
        "x-api-key",
        "x-team-id",
    ]


async def test_the_configured_base_url_and_timeout_are_the_ones_used():
    """Check the configured host and read timeout."""
    client, scripted = http(
        httpx.Response(200, json={"data": {}}),
        base_url = "https://example.invalid",
        timeout  = 2.5,
    )
    await client.get(PATH)
    await client.aclose()

    assert str(scripted.requests[0].url) == f"https://example.invalid{PATH}"
    assert client._client.timeout.read == 2.5


async def test_params_reach_the_request_and_the_response_key():
    """Check the sent query and its canonical storage key."""
    client, scripted = http(httpx.Response(200, json={"data": []}))
    response = await client.get(
        "/pokemon/v1/cards",
        {"page_size": 100, "page": 2},
    )
    await client.aclose()

    assert scripted.requests[0].url.params["page"] == "2"
    assert response.request_key == "/pokemon/v1/cards?page=2&page_size=100"


# ── Status Mapping ───────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    ("status", "body", "expected", "requests"),
    [
        (400, {"error": "Bad request"},    APIError,             1),
        (401, {"error": "Unauthorized"},   AuthenticationError,  1),
        (403, {"error": "Forbidden"},      AuthorizationError,   1),
        (403, CAPPED,                      CreditCapError,       1),
        (404, NOT_FOUND,                   NotFoundError,        1),
        (422, {"error": "Unprocessable"},  APIError,             1),
        (429, {"error": "Slow down"},      RateLimitError,       4),
        (500, {"error": "Internal"},       ServerError,          1),
        (503, {"error": "Unavailable"},    ServerError,          1),
    ],
    ids = "400 401 403 capped-403 404 422 429 500 503".split(),
)
async def test_each_retry_row_spends_the_right_number_of_requests(
    slept:    list[float],
    status:   int,
    body:     dict,
    expected: type[APIError],
    requests: int,
):
    """Check the exception and retry count for each status."""
    client, scripted = http(httpx.Response(status, json=body), max_retries=3)
    with pytest.raises(expected) as caught:
        await client.get(PATH)
    await client.aclose()

    assert type(caught.value) is expected
    assert caught.value.status_code == status
    assert len(scripted.requests) == requests
    assert len(slept) == requests - 1


async def test_a_4xx_the_table_does_not_name_is_still_a_scrydex_error():
    """Check that an unmapped 4xx raises an SDK error."""
    client, _ = http(httpx.Response(400, json={"error": "Bad request"}))
    with pytest.raises(APIError) as caught:
        await client.get(PATH)
    await client.aclose()

    assert not isinstance(caught.value, httpx.HTTPError)
    assert str(caught.value) == f"GET {PATH} -> 400: Bad request"


async def test_a_body_that_is_not_json_still_reports_the_status():
    """Check that a non-JSON error retains its status and text."""
    client, _ = http(httpx.Response(418, content=b"<html>teapot</html>"))
    with pytest.raises(APIError) as caught:
        await client.get(PATH)
    await client.aclose()

    assert caught.value.status_code == 418
    assert "teapot" in str(caught.value)


# ── Retries And Backoff ──────────────────────────────────────────────────────

async def test_a_dropped_connection_is_retried_and_then_raised_as_itself():
    """Check that the final connection error propagates unchanged."""
    client, scripted = http(httpx.ConnectError("no route to host"))
    with pytest.raises(httpx.ConnectError):
        await client.get(PATH)
    await client.aclose()

    assert len(scripted.requests) == 4


async def test_a_read_timeout_is_retried():
    """Check that a read timeout consumes the retry budget."""
    client, scripted = http(httpx.ReadTimeout("too slow"), max_retries=2)
    with pytest.raises(httpx.ReadTimeout):
        await client.get(PATH)
    await client.aclose()

    assert len(scripted.requests) == 3


async def test_a_transient_failure_clears_on_a_later_attempt():
    """Check that retryable failures can be followed by success."""
    client, scripted = http(
        httpx.ConnectError("down"),
        httpx.Response(429, json={"error": "Slow"}),
        httpx.Response(200, json={"data": {"id": "me1-1"}}),
    )
    response = await client.get(PATH)
    await client.aclose()

    assert response.data == {"id": "me1-1"}
    assert len(scripted.requests) == 3


async def test_max_retries_zero_sends_exactly_one_request(slept: list[float]):
    """Check that a zero retry budget sends one request without waiting."""
    client, scripted = http(
        httpx.Response(429, json={"error": "Slow"}),
        max_retries=0,
    )
    with pytest.raises(RateLimitError):
        await client.get(PATH)
    await client.aclose()

    assert len(scripted.requests) == 1
    assert slept == []


async def test_the_backoff_grows_jittered_and_stays_under_its_ceiling(
    slept: list[float],
):
    """Check that each delay stays within the capped backoff schedule."""
    client, _ = http(httpx.Response(429, json={"error": "Slow"}), max_retries=8)
    with pytest.raises(RateLimitError):
        await client.get(PATH)
    await client.aclose()

    ceilings = [
        min(transport_module.BACKOFF_BASE * 2**attempt,
            transport_module.BACKOFF_CEILING)
        for attempt in range(len(slept))
    ]
    assert len(slept) == 8
    assert ceilings == sorted(ceilings), "the schedule must not shrink"
    assert all(
        0.0 <= delay <= ceiling for delay, ceiling in zip(slept, ceilings)
    )


async def test_a_retry_after_in_seconds_is_honoured(slept: list[float]):
    """Check that a numeric retry delay is used as given."""
    client, _ = http(
        httpx.Response(
            429,
            json={"error": "Slow"},
            headers={"Retry-After": "2"},
        ),
        httpx.Response(200, json={"data": {}}),
    )
    await client.get(PATH)
    await client.aclose()

    assert slept == [2.0]


async def test_a_retry_after_http_date_is_honoured(slept: list[float]):
    """Check that a retry date is converted to seconds from now."""
    when = utcnow() + timedelta(seconds=4)
    client, _ = http(
        httpx.Response(
            429,
            json    = {"error": "Slow"},
            headers = {"Retry-After": email.utils.format_datetime(when)},
        ),
        httpx.Response(200, json={"data": {}}),
    )
    await client.get(PATH)
    await client.aclose()

    assert 0.0 < slept[0] <= 4.0


async def test_a_retry_after_date_without_a_zone_is_read_as_utc(
    slept: list[float],
):
    """Check that a retry date without an offset is treated as UTC."""
    when = (utcnow() + timedelta(seconds=3)).strftime("%a, %d %b %Y %H:%M:%S")
    client, _ = http(
        httpx.Response(
            429,
            json={"error": "Slow"},
            headers={"Retry-After": when},
        ),
        httpx.Response(200, json={"data": {}}),
    )
    await client.get(PATH)
    await client.aclose()

    assert 0.0 < slept[0] <= 3.0


async def test_an_unparseable_retry_after_falls_back_to_the_backoff(
    slept: list[float],
):
    """Check that an invalid retry header uses jittered backoff."""
    client, _ = http(
        httpx.Response(
            429,
            json={"error": "Slow"},
            headers={"Retry-After": "soon"},
        ),
        httpx.Response(200, json={"data": {}}),
    )
    await client.get(PATH)
    await client.aclose()

    assert len(slept) == 1
    assert slept[0] <= transport_module.BACKOFF_CEILING


async def test_a_retry_after_above_the_ceiling_raises_at_once(
    slept: list[float],
):
    """Check that an excessive delay is reported without waiting."""
    client, scripted = http(
        httpx.Response(
            429,
            json={"error": "Slow"},
            headers={"Retry-After": "3600"},
        ),
    )
    with pytest.raises(RateLimitError) as caught:
        await client.get(PATH)
    await client.aclose()

    assert len(scripted.requests) == 1
    assert slept == []
    assert caught.value.retry_after == 3600.0


async def test_a_5xx_does_not_honour_retry_after_because_it_is_not_retried(
    slept: list[float],
):
    """Check that a retry header never triggers a retry for a 5xx."""
    client, scripted = http(
        httpx.Response(503, json={"error": "No"}, headers={"Retry-After": "1"}),
    )
    with pytest.raises(ServerError):
        await client.get(PATH)
    await client.aclose()

    assert len(scripted.requests) == 1
    assert slept == []


async def test_a_retry_is_logged_once_at_warning(
    caplog: pytest.LogCaptureFixture,
):
    """Check the retry warning count and absence of credentials."""
    client, _ = http(
        httpx.Response(429, json={"error": "Slow"}),
        httpx.Response(200, json={"data": {}}),
    )
    with caplog.at_level(logging.DEBUG, logger="scrydex.api.http"):
        await client.get(PATH)
    await client.aclose()

    levels = [record.levelno for record in caplog.records]
    assert levels.count(logging.WARNING) == 1
    assert all(
        SENTINEL not in record.getMessage() for record in caplog.records
    )


# ── Credit Cap ───────────────────────────────────────────────────────────────

async def test_a_latched_cap_sends_nothing_on_the_next_call():
    """Check that the next call reuses the error without sending."""
    client, scripted = http(httpx.Response(403, json=CAPPED))
    with pytest.raises(CreditCapError) as first:
        await client.get(PATH)
    with pytest.raises(CreditCapError) as second:
        await client.get("/pokemon/v1/cards/me1-2")
    await client.aclose()

    assert len(scripted.requests) == 1
    assert second.value is first.value


async def test_the_latch_exempts_the_usage_endpoint():
    """Check that a capped client can still read account usage."""
    client, scripted = http(
        httpx.Response(403, json=CAPPED),
        httpx.Response(200, json={"data": {"credits_remaining": 0}}),
    )
    with pytest.raises(CreditCapError):
        await client.get(PATH)
    response = await client.get(USAGE_PATH)
    await client.aclose()

    assert len(scripted.requests) == 2
    assert response.data == {"credits_remaining": 0}


async def test_a_plain_403_does_not_latch():
    """Check that a plain 403 leaves later requests enabled."""
    client, scripted = http(httpx.Response(403, json={"error": "Forbidden"}))
    for _ in range(2):
        with pytest.raises(AuthorizationError):
            await client.get(PATH)
    await client.aclose()

    assert len(scripted.requests) == 2


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (400, {"error": "Bad request"}),
        (401, {"error": "Unauthorized"}),
        (403, CAPPED),
        (404, NOT_FOUND),
        (429, {"error": "Slow down"}),
        (503, {"error": "Unavailable"}),
    ],
    ids = "400 401 capped 404 429 503".split(),
)
async def test_no_credential_reaches_a_message_or_a_log(
    caplog: pytest.LogCaptureFixture,
    status: int,
    body:   dict,
):
    """Check that API errors and logs omit the API key."""
    client, _ = http(httpx.Response(status, json=body), max_retries=1)
    with caplog.at_level(logging.DEBUG, logger="scrydex"):
        with pytest.raises(APIError) as caught:
            await client.get(PATH)
    await client.aclose()

    assert SENTINEL not in str(caught.value)
    assert SENTINEL not in repr(caught.value)
    assert SENTINEL not in caplog.text
    assert caplog.records, "the transport logs at least one line per attempt"
