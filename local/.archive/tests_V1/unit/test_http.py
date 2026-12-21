"""The transport of docs/reference/http.md, offline and with no credentials.

Every row of its retry table is a test here, and every test asserts the
number of requests the scripted transport actually saw — because a retry is
a real credit and the arithmetic is the protection.

The response bodies are the ones recorded on 2026-11-11 and 2026-11-12 and
written into http.md; the ``CREDIT_CAP_HIT`` body is verbatim from
``scripts/probe_results/capped_rejection_cost.json``, inlined because
``scripts/`` is not in git and CI has to be able to run this.
"""

from __future__ import annotations

import json
import logging
import traceback

import httpx
import pytest

from scrydex_v1 import errors
from scrydex_v1.config import ScrydexConfig
from scrydex_v1.http import client as http
from scrydex_v1.http import HTTPClient

pytestmark = pytest.mark.anyio

SENTINEL = "SENTINEL-KEY-DO-NOT-PRINT"

NOT_FOUND_BODY = {
    "error": "Card not found",
    "_cache_metadata": {
        "source": "api",
        "timestamp": "2026-11-11T05:38:07Z",
        "key": "/pokemon/v1/cards/probe-does-not-exist-00000",
    },
}
CAPPED_BODY = {"error": {"message": "Credit cap enforced.", "code": "CREDIT_CAP_HIT"}}


def config(**overrides) -> ScrydexConfig:
    return ScrydexConfig(api_key=SENTINEL, team_id="team-1", **overrides)


@pytest.fixture
def slept(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record what the transport would have slept, and never sleep."""
    delays: list[float] = []

    async def recorder(seconds: float) -> None:
        delays.append(seconds)

    monkeypatch.setattr(http, "sleep", recorder)
    return delays


# --- Phase 3.2: construction, one request, lifecycle -------------------------

async def test_construction_performs_no_io(mock_api) -> None:
    transport = mock_api(httpx.Response(200, json={}))
    HTTPClient(config(), transport=transport)
    assert transport.requests == []


async def test_the_three_headers_and_no_fourth(mock_api) -> None:
    transport = mock_api(httpx.Response(200, json={}))
    async with HTTPClient(config(), transport=transport) as transport_client:
        await transport_client.get("/pokemon/v1/cards/sv1-1")

    headers = transport.requests[0].headers
    assert headers["X-Api-Key"] == SENTINEL
    assert headers["X-Team-ID"] == "team-1"
    assert headers["Accept"] == "application/json"
    assert [name for name in headers if name.lower().startswith("x-")] == [
        "x-api-key",
        "x-team-id",
    ]


async def test_params_reach_the_request(mock_api) -> None:
    transport = mock_api(httpx.Response(200, json={}))
    async with HTTPClient(config(), transport=transport) as transport_client:
        await transport_client.get("/pokemon/v1/cards", params={"q": "name:pikachu"})
    assert transport.requests[0].url.params["q"] == "name:pikachu"


async def test_the_base_url_is_the_configured_one(mock_api) -> None:
    transport = mock_api(httpx.Response(200, json={}))
    async with HTTPClient(
        config(base_url="https://example.invalid"), transport=transport
    ) as transport_client:
        await transport_client.get("/pokemon/v1/cards/sv1-1")
    assert str(transport.requests[0].url).startswith("https://example.invalid/")


async def test_a_200_body_is_returned_whole(mock_api) -> None:
    """Including _cache_metadata: the layer that validates is the one that strips."""
    transport = mock_api(httpx.Response(200, json=NOT_FOUND_BODY))
    async with HTTPClient(config(), transport=transport) as transport_client:
        body = await transport_client.get("/pokemon/v1/cards/sv1-1")
    assert body == NOT_FOUND_BODY
    assert "_cache_metadata" in body


async def test_close_is_idempotent(mock_api) -> None:
    transport_client = HTTPClient(config(), transport=mock_api(httpx.Response(200)))
    await transport_client.close()
    await transport_client.close()


async def test_a_request_after_close_raises_a_scrydex_error(mock_api) -> None:
    transport = mock_api(httpx.Response(200, json={}))
    transport_client = HTTPClient(config(), transport=transport)
    await transport_client.close()
    with pytest.raises(errors.HTTPError):
        await transport_client.get("/pokemon/v1/cards/sv1-1")
    assert transport.requests == []


async def test_it_is_an_async_context_manager_with_no_client(mock_api) -> None:
    transport = mock_api(httpx.Response(200, json={"ok": True}))
    async with HTTPClient(config(), transport=transport) as transport_client:
        assert await transport_client.get("/anything") == {"ok": True}
    with pytest.raises(errors.HTTPError):
        await transport_client.get("/anything")


# --- Phase 3.3: status and body translation ---------------------------------

@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (400, {"error": "Bad request"}, errors.APIError),
        (401, {"error": "Unauthorized"}, errors.AuthenticationError),
        (403, {"error": "Forbidden"}, errors.AuthorizationError),
        (403, CAPPED_BODY, errors.CreditCapError),
        (404, NOT_FOUND_BODY, errors.NotFoundError),
        (418, {"error": "No"}, errors.APIError),
        (501, {"error": "Not implemented"}, errors.ServerError),
    ],
)
async def test_each_status_maps_to_its_exception(
    mock_api, status: int, body: dict, expected: type[errors.APIError]
) -> None:
    transport = mock_api(httpx.Response(status, json=body))
    async with HTTPClient(config(), transport=transport) as transport_client:
        with pytest.raises(expected) as caught:
            await transport_client.get("/pokemon/v1/cards/sv1-1")

    assert type(caught.value) is expected
    assert caught.value.status_code == status
    # The API's own message, not a fixed string.
    detail = body["error"]
    assert (detail if isinstance(detail, str) else detail["message"]) in str(
        caught.value
    )
    assert len(transport.requests) == 1


async def test_a_capped_403_is_a_cap_error_and_not_an_authorization_error(
    mock_api,
) -> None:
    """The cap check runs ahead of the plain 403 mapping."""
    transport = mock_api(httpx.Response(403, json=CAPPED_BODY))
    async with HTTPClient(config(), transport=transport) as transport_client:
        with pytest.raises(errors.CreditCapError) as caught:
            await transport_client.get("/pokemon/v1/cards/sv1-1")
    assert "account setting" in str(caught.value)
    assert not isinstance(caught.value, errors.AuthorizationError)


@pytest.mark.parametrize(
    "body",
    [
        "a string error",
        {"message": "Credit cap enforced.", "code": "CREDIT_CAP_HIT"},
        ["a", "list"],
        {},
        None,
        42,
        b"\xff\xfe not json at all",
    ],
    ids=["string", "object", "list", "empty", "none", "number", "bytes"],
)
def test_error_detail_never_raises(body: object) -> None:
    message, code = http._error_detail({"error": body})
    assert code is None or isinstance(code, str)
    assert message is None or isinstance(message, str)


def test_error_detail_on_a_body_that_is_not_a_mapping() -> None:
    assert http._error_detail(None) == (None, None)
    assert http._error_detail([1, 2]) == (None, None)
    assert http._error_detail(b"\xff\xfe") == (None, None)


def test_both_recorded_error_shapes_parse() -> None:
    assert http._error_detail(NOT_FOUND_BODY) == ("Card not found", None)
    assert http._error_detail(CAPPED_BODY) == ("Credit cap enforced.", "CREDIT_CAP_HIT")


async def test_a_malformed_body_on_a_404_is_an_api_error(mock_api) -> None:
    transport = mock_api(httpx.Response(404, content=b"<html>gateway</html>"))
    async with HTTPClient(config(), transport=transport) as transport_client:
        with pytest.raises(errors.NotFoundError) as caught:
            await transport_client.get("/pokemon/v1/cards/sv1-1")
    assert isinstance(caught.value, errors.APIError)
    assert caught.value.status_code == 404
    assert isinstance(caught.value.__cause__, json.JSONDecodeError)


async def test_a_malformed_body_on_a_200_is_an_api_error(mock_api) -> None:
    transport = mock_api(httpx.Response(200, content=b"not json"))
    async with HTTPClient(config(), transport=transport) as transport_client:
        with pytest.raises(errors.APIError) as caught:
            await transport_client.get("/pokemon/v1/cards/sv1-1")
    assert caught.value.status_code == 200
    assert isinstance(caught.value.__cause__, json.JSONDecodeError)


async def test_a_timeout_becomes_a_timeout_error_preserving_its_cause(
    mock_api, slept
) -> None:
    transport = mock_api(httpx.ReadTimeout("too slow"))
    async with HTTPClient(config(), transport=transport) as transport_client:
        with pytest.raises(errors.TimeoutError) as caught:
            await transport_client.get("/pokemon/v1/cards/sv1-1")
    assert isinstance(caught.value.__cause__, httpx.ReadTimeout)
    assert caught.value.cause is caught.value.__cause__


async def test_a_transport_failure_becomes_an_http_error_preserving_its_cause(
    mock_api, slept
) -> None:
    transport = mock_api(httpx.ConnectError("no route to host"))
    async with HTTPClient(config(), transport=transport) as transport_client:
        with pytest.raises(errors.HTTPError) as caught:
            await transport_client.get("/pokemon/v1/cards/sv1-1")
    assert not isinstance(caught.value, errors.TimeoutError)
    assert isinstance(caught.value.__cause__, httpx.ConnectError)


async def test_the_message_names_method_path_and_status(mock_api) -> None:
    transport = mock_api(httpx.Response(404, json=NOT_FOUND_BODY))
    async with HTTPClient(config(), transport=transport) as transport_client:
        with pytest.raises(errors.NotFoundError) as caught:
            await transport_client.get("/pokemon/v1/cards/sv1-1")
    assert str(caught.value) == "GET /pokemon/v1/cards/sv1-1: 404 Card not found"


# --- Phase 3.3.7: the credential rule, as a test rather than a claim --------

@pytest.mark.parametrize(
    ("status", "body"),
    [
        (400, {"error": "Bad request"}),
        (401, {"error": "Unauthorized"}),
        (403, {"error": "Forbidden"}),
        (403, CAPPED_BODY),
        (404, NOT_FOUND_BODY),
        (429, {"error": "Slow down"}),
        (500, {"error": "Internal"}),
        (503, {"error": "Unavailable"}),
        (200, b"not json"),
    ],
    ids=["400", "401", "403", "capped", "404", "429", "500", "503", "unparseable"],
)
async def test_no_credential_reaches_a_message_or_a_log(
    mock_api,
    caplog: pytest.LogCaptureFixture,
    slept,
    status: int,
    body: dict | bytes,
) -> None:
    response = (
        httpx.Response(status, content=body)
        if isinstance(body, bytes)
        else httpx.Response(status, json=body)
    )
    transport = mock_api(response)
    with caplog.at_level(logging.DEBUG, logger="scrydex"):
        async with HTTPClient(
            config(max_retries=1), transport=transport
        ) as transport_client:
            with pytest.raises(errors.ScrydexError) as caught:
                await transport_client.get("/pokemon/v1/cards/sv1-1")

    exc = caught.value
    rendered = "".join(traceback.format_exception(exc))
    assert SENTINEL not in str(exc)
    assert SENTINEL not in repr(exc)
    assert SENTINEL not in rendered
    assert SENTINEL not in caplog.text
    assert caplog.records, "the transport logs at least one line per attempt"


# --- Phase 3.4: retries, backoff and Retry-After ----------------------------

@pytest.mark.parametrize(
    ("answer", "expected", "requests"),
    [
        (httpx.Response(400, json={"error": "Bad"}), errors.APIError, 1),
        (httpx.Response(401, json={"error": "No"}), errors.AuthenticationError, 1),
        (httpx.Response(403, json={"error": "No"}), errors.AuthorizationError, 1),
        (httpx.Response(403, json=CAPPED_BODY), errors.CreditCapError, 1),
        (httpx.Response(404, json=NOT_FOUND_BODY), errors.NotFoundError, 1),
        (httpx.Response(501, json={"error": "No"}), errors.ServerError, 1),
        (httpx.Response(429, json={"error": "Slow"}), errors.RateLimitError, 4),
        (httpx.Response(500, json={"error": "No"}), errors.ServerError, 4),
        (httpx.Response(502, json={"error": "No"}), errors.ServerError, 4),
        (httpx.Response(503, json={"error": "No"}), errors.ServerError, 4),
        (httpx.Response(504, json={"error": "No"}), errors.ServerError, 4),
        (httpx.ConnectError("down"), errors.HTTPError, 4),
        (httpx.ReadTimeout("slow"), errors.TimeoutError, 4),
    ],
    ids=[
        "400",
        "401",
        "403",
        "capped-403",
        "404",
        "other-5xx",
        "429",
        "500",
        "502",
        "503",
        "504",
        "connect-error",
        "read-timeout",
    ],
)
async def test_each_retry_row_spends_the_right_number_of_requests(
    mock_api,
    slept,
    answer: httpx.Response | BaseException,
    expected: type[errors.ScrydexError],
    requests: int,
) -> None:
    transport = mock_api(answer)
    async with HTTPClient(config(max_retries=3), transport=transport) as client:
        with pytest.raises(expected):
            await client.get("/pokemon/v1/cards/sv1-1")
    assert len(transport.requests) == requests
    assert len(slept) == requests - 1


async def test_a_transient_failure_clears_on_a_later_attempt(mock_api, slept) -> None:
    transport = mock_api(
        httpx.Response(503),
        httpx.Response(503),
        httpx.Response(200, json={"id": "sv1-1"}),
    )
    async with HTTPClient(config(), transport=transport) as client:
        assert await client.get("/pokemon/v1/cards/sv1-1") == {"id": "sv1-1"}
    assert len(transport.requests) == 3


async def test_max_retries_zero_sends_exactly_one_request(mock_api, slept) -> None:
    transport = mock_api(httpx.Response(503, json={"error": "No"}))
    async with HTTPClient(config(max_retries=0), transport=transport) as client:
        with pytest.raises(errors.ServerError):
            await client.get("/pokemon/v1/cards/sv1-1")
    assert len(transport.requests) == 1
    assert slept == []


async def test_the_backoff_stays_under_its_ceiling(mock_api, slept) -> None:
    transport = mock_api(httpx.Response(503, json={"error": "No"}))
    async with HTTPClient(config(max_retries=8), transport=transport) as client:
        with pytest.raises(errors.ServerError):
            await client.get("/pokemon/v1/cards/sv1-1")

    ceilings = [
        min(http.BACKOFF_BASE * 2**attempt, http.BACKOFF_CEILING)
        for attempt in range(len(slept))
    ]
    assert ceilings == sorted(ceilings), "the schedule must not shrink"
    assert all(0.0 <= delay <= ceiling for delay, ceiling in zip(slept, ceilings))
    assert max(slept) <= http.BACKOFF_CEILING


async def test_a_retry_after_in_seconds_is_honoured(mock_api, slept) -> None:
    transport = mock_api(
        httpx.Response(429, json={"error": "Slow"}, headers={"Retry-After": "2"}),
        httpx.Response(200, json={"ok": True}),
    )
    async with HTTPClient(config(), transport=transport) as client:
        assert await client.get("/pokemon/v1/cards/sv1-1") == {"ok": True}
    assert slept == [2.0]


async def test_a_retry_after_http_date_is_honoured(mock_api, slept) -> None:
    import email.utils
    import datetime

    when = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=4)
    transport = mock_api(
        httpx.Response(
            429,
            json={"error": "Slow"},
            headers={"Retry-After": email.utils.format_datetime(when)},
        ),
        httpx.Response(200, json={"ok": True}),
    )
    async with HTTPClient(config(), transport=transport) as client:
        await client.get("/pokemon/v1/cards/sv1-1")
    assert 0.0 < slept[0] <= 4.0


async def test_an_unparseable_retry_after_falls_back_to_the_backoff(
    mock_api, slept
) -> None:
    transport = mock_api(
        httpx.Response(429, json={"error": "Slow"}, headers={"Retry-After": "soon"}),
        httpx.Response(200, json={"ok": True}),
    )
    async with HTTPClient(config(), transport=transport) as client:
        await client.get("/pokemon/v1/cards/sv1-1")
    assert len(slept) == 1
    assert slept[0] <= http.BACKOFF_CEILING


async def test_a_retry_after_above_the_ceiling_raises_at_once(mock_api, slept) -> None:
    transport = mock_api(
        httpx.Response(429, json={"error": "Slow"}, headers={"Retry-After": "3600"})
    )
    async with HTTPClient(config(), transport=transport) as client:
        with pytest.raises(errors.RateLimitError):
            await client.get("/pokemon/v1/cards/sv1-1")
    assert len(transport.requests) == 1
    assert slept == []


async def test_a_latched_cap_sends_nothing_on_the_next_call(mock_api, slept) -> None:
    transport = mock_api(httpx.Response(403, json=CAPPED_BODY))
    async with HTTPClient(config(), transport=transport) as client:
        with pytest.raises(errors.CreditCapError) as first:
            await client.get("/pokemon/v1/cards/sv1-1")
        with pytest.raises(errors.CreditCapError) as second:
            await client.get("/pokemon/v1/cards/sv1-2")
    assert len(transport.requests) == 1
    assert second.value is first.value


async def test_a_retry_is_logged_at_warning_because_it_may_bill(
    mock_api, slept, caplog: pytest.LogCaptureFixture
) -> None:
    transport = mock_api(httpx.Response(503), httpx.Response(200, json={}))
    with caplog.at_level(logging.DEBUG, logger="scrydex.http"):
        async with HTTPClient(config(), transport=transport) as client:
            await client.get("/pokemon/v1/cards/sv1-1")

    levels = [record.levelno for record in caplog.records]
    assert levels.count(logging.WARNING) == 1
    assert levels.count(logging.DEBUG) == 2
    assert all(
        SENTINEL not in record.getMessage() for record in caplog.records
    )


async def test_a_503_ignores_retry_after_and_uses_the_backoff(mock_api, slept) -> None:
    """http.md gives the 5xx rows plain backoff; only the 429 row honours it."""
    transport = mock_api(
        httpx.Response(503, json={"error": "No"}, headers={"Retry-After": "3600"})
    )
    async with HTTPClient(config(max_retries=2), transport=transport) as client:
        with pytest.raises(errors.ServerError):
            await client.get("/pokemon/v1/cards/sv1-1")
    assert len(transport.requests) == 3
    assert all(delay <= http.BACKOFF_CEILING for delay in slept)
