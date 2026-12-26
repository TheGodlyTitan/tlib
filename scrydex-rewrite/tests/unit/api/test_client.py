from __future__ import annotations
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from typing import Any
from urllib.parse import urlencode
import asyncio
import email.utils
import logging

from endpoint import (
    EndpointTimeoutError,
    TransportError,
    EndpointError,
    ResponseError,
)
from endpoint.testing import check_operations
import pytest

from scrydex.errors import (
    ConnectionFailedError,
    AuthenticationError,
    AuthorizationError,
    CreditCapError,
    RateLimitError,
    NotFoundError,
    LibraryError,
    ServerError,
    APIError,
)
from scrydex.api import ApiClient, USAGE_PATH
from scrydex.api.auth import ScrydexAuth
from scrydex.api.failures import translate_failure
from scrydex.api.retries import ScrydexRetries
from scrydex.config import ScrydexConfig
from scrydex.utils import utcnow

from support.scripted import answer, api_client, SENTINEL


PATH = "/pokemon/v1/cards/me1-1"
OK   = answer(body={"data": {"id": "me1-1"}})
SLOW = answer(429, {"error": "Slow"})
CAPPED = {
    "error": {"message": "Credit cap reached.", "code": "CREDIT_CAP_HIT"},
}


async def get_card(client: ApiClient, card_id: str = "me1-1") -> Any:
    """Read one card through the declared operation."""
    cards = client.game.bind(game="pokemon").cards
    return await client.send(cards.record_request(card_id))


# ── Requests ─────────────────────────────────────────────────────────────────

def test_every_declaration_is_sound():
    client, _ = api_client(OK)
    check_operations(client)


async def test_only_the_sdk_headers_are_sent():
    client, transport = api_client(OK)
    await get_card(client)

    assert dict(transport.last.headers) == {
        "Accept":    "application/json",
        "X-Api-Key": SENTINEL,
        "X-Team-ID": "team-1",
    }


async def test_the_base_url_and_timeout_come_from_the_config():
    client, transport = api_client(
        OK, base_url="https://example.invalid/proxy", timeout=2.5,
    )
    response = await get_card(client)

    assert transport.last.url == f"https://example.invalid/proxy{PATH}"
    assert transport.last.timeout == 2.5
    assert response.path == PATH


async def test_a_page_is_keyed_by_its_path_and_sorted_query():
    client, transport = api_client(answer(body={"data": [], "total_count": 0}))
    cards    = client.game.bind(game="pokemon").cards
    request  = cards.page_request(2, 100, include="prices")
    response = await client.send(request)

    assert dict(transport.last.query) == {
        "page": "2", "page_size": "100", "include": "prices",
    }
    assert request.key == (
        "/pokemon/v1/cards?include=prices&page=2&page_size=100"
    )
    assert response.request_key == request.key


async def test_nested_and_localized_paths():
    client, transport = api_client(answer(body={"data": [], "total_count": 0}))
    japanese   = client.localized.bind(game="pokemon", language="ja")
    expansions = client.game.bind(game="onepiece").expansions
    cards      = client.game.bind(game="pokemon").cards
    requests   = [
        japanese.cards.page_request(1, 100),
        expansions.bind(expansion_id="OP01").sealed.page_request(1, 100),
        expansions.bind(expansion_id="OP01").cards.page_request(1, 100),
        cards.bind(card_id="me1-1").listings.page_request(
            1, 100, order_by="-sold_at",
        ),
    ]
    for request in requests:
        await client.send(request)

    assert [call.path for call in transport.calls] == [
        "/pokemon/v1/ja/cards",
        "/onepiece/v1/expansions/OP01/sealed",
        "/onepiece/v1/expansions/OP01/cards",
        "/pokemon/v1/cards/me1-1/listings",
    ]
    assert dict(transport.last.query)["orderBy"] == "-sold_at"
    # Storage finds an answer by its key, so the key must be what was sent.
    assert [request.key for request in requests] == [
        f"{call.path}?{urlencode(sorted(call.query))}"
        for call in transport.calls
    ]


async def test_a_record_is_keyed_by_what_is_sent():
    client, transport = api_client(OK)
    cards = client.game.bind(game="pokemon").cards
    for card_id in ("me1-1", "a b", "a/b", "é"):
        request = cards.record_request(card_id, include="prices")
        await client.send(request)
        assert request.path == transport.last.path
        assert request.key == f"{transport.last.path}?include=prices"
        assert transport.last.query == (("include", "prices"),)


@pytest.mark.parametrize("card_id", ["", ".."])
async def test_an_id_that_would_change_the_path_is_refused(card_id: str):
    client, transport = api_client(OK)
    with pytest.raises(LibraryError):
        await get_card(client, card_id)
    assert transport.calls == []


# ── Failures ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    ("status", "body", "expected", "requests"),
    [
        (400, {"error": "Bad request"},   APIError,            1),
        (401, {"error": "Unauthorized"},  AuthenticationError, 1),
        (403, {"error": "Forbidden"},     AuthorizationError,  1),
        (403, CAPPED,                     CreditCapError,      1),
        (404, {"error": "No such card"},  NotFoundError,       1),
        (422, {"error": "Unprocessable"}, APIError,            1),
        (429, {"error": "Slow down"},     RateLimitError,      4),
        (500, {"error": "Internal"},      ServerError,         1),
        (502, {"error": "Bad gateway"},   ServerError,         1),
        (503, {"error": "Unavailable"},   ServerError,         1),
        (504, {"error": "Timeout"},       ServerError,         1),
    ],
)
async def test_each_status_raises_its_error_after_its_attempts(
    slept:    list[float],
    caplog:   pytest.LogCaptureFixture,
    status:   int,
    body:     dict[str, Any],
    expected: type[APIError],
    requests: int,
):
    client, transport = api_client(answer(status, body))
    with caplog.at_level(logging.DEBUG), pytest.raises(APIError) as caught:
        await get_card(client)

    assert type(caught.value) is expected
    assert not isinstance(caught.value, EndpointError)
    assert caught.value.status_code == status
    assert len(transport.calls) == requests
    assert len(slept) == requests - 1
    assert SENTINEL not in f"{caught.value!r} {caught.value} {caplog.text}"


async def test_a_redirect_is_not_followed():
    client, transport = api_client(
        answer(302, {}, {"Location": "https://elsewhere.invalid/"}),
    )
    with pytest.raises(APIError, match="302"):
        await get_card(client)
    assert len(transport.calls) == 1


async def test_a_closed_client_raises_the_sdk_error():
    client, transport = api_client(OK)
    await client.close()
    with pytest.raises(LibraryError, match="closed"):
        client.game.bind(game="pokemon")
    with pytest.raises(LibraryError, match="closed"):
        await client.send(client.account.usage_request())
    assert transport.calls == []


def test_the_credentials_have_no_repr():
    assert SENTINEL not in repr(ScrydexAuth(SENTINEL, SENTINEL))


async def test_an_error_keeps_the_message_and_code_the_api_sent():
    client, _ = api_client(answer(403, CAPPED))
    with pytest.raises(CreditCapError) as caught:
        await get_card(client)

    error = caught.value
    assert (error.path, error.message, error.code) == (
        PATH, "Credit cap reached.", "CREDIT_CAP_HIT",
    )
    assert str(error) == (
        f"GET {PATH} -> 403: CREDIT_CAP_HIT: Credit cap reached."
    )


async def test_not_found_names_the_record():
    client, _ = api_client(answer(404, {"error": "Card not found"}))
    with pytest.raises(NotFoundError) as caught:
        await get_card(client, "no such")

    error = caught.value
    assert (error.tcg, error.resource, error.id) == (
        "pokemon", "cards", "no such",
    )


@pytest.mark.parametrize(
    "body", [b"<html>teapot</html>", b"\xff teapot"],
)
async def test_an_error_body_that_is_not_json_is_quoted(body: bytes):
    client, _ = api_client(answer(418, body))
    with pytest.raises(APIError, match="418.*teapot"):
        await get_card(client)


@pytest.mark.parametrize("body", [b"<html>", b"[]", b"{}"])
async def test_a_success_that_is_not_an_answer_raises(body: bytes):
    client, _ = api_client(answer(200, body))
    with pytest.raises(APIError, match="not a Scrydex answer"):
        await get_card(client)


def test_an_answer_endpoint_cannot_read_is_the_apis_failure():
    error = translate_failure(PATH, ResponseError("not JSON"))
    assert type(error) is APIError
    assert str(error) == f"GET {PATH} -> not JSON"


# ── Retries ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("failure", [
    TransportError("no route to host"),
    EndpointTimeoutError("too slow"),
])
async def test_a_lost_connection_is_retried_then_raised(
    slept: list[float], failure: Exception,
):
    client, transport = api_client(failure, max_retries=2)
    with pytest.raises(ConnectionFailedError) as caught:
        await get_card(client)

    assert caught.value.path == PATH
    assert caught.value.__cause__ is failure
    assert len(transport.calls) == 3
    assert len(slept) == 2


async def test_a_failure_that_clears_is_not_seen(
    slept: list[float], caplog: pytest.LogCaptureFixture,
):
    client, _ = api_client(TransportError("down"), SLOW, OK)
    with caplog.at_level(logging.WARNING, logger="scrydex"):
        response = await get_card(client)

    assert response.data == {"id": "me1-1"}
    assert len(caplog.records) == len(slept) == 2


async def test_no_retries_sends_once(slept: list[float]):
    client, transport = api_client(SLOW, max_retries=0)
    with pytest.raises(RateLimitError):
        await get_card(client)
    assert len(transport.calls) == 1
    assert slept == []


def test_the_backoff_schedule():
    policy = ScrydexRetries(3)
    assert (policy.max_attempts, policy.base_delay, policy.max_delay) == (
        4, 0.5, 8.0,
    )
    assert policy.statuses == {429}


async def test_a_server_error_is_not_repeated_even_when_invited(
    slept: list[float],
):
    client, transport = api_client(
        answer(503, {}, {"Retry-After": "1"}), OK,
    )
    with pytest.raises(ServerError):
        await get_card(client)
    assert len(transport.calls) == 1


async def test_logs_name_each_request_and_retry(
    slept: list[float], caplog: pytest.LogCaptureFixture,
):
    client, _ = api_client(SLOW, OK)
    with caplog.at_level(logging.DEBUG, logger="scrydex"):
        await get_card(client)
    first, retry, last = [record.getMessage() for record in caplog.records]
    assert first == f"GET {PATH}"
    assert f"GET {PATH} -> 429" in retry
    assert last == f"GET {PATH} -> 200"


async def test_waits_stay_under_a_doubling_ceiling(slept: list[float]):
    client, _ = api_client(SLOW, max_retries=8)
    with pytest.raises(RateLimitError):
        await get_card(client)

    ceilings = [min(0.5 * 2**attempt, 8.0) for attempt in range(8)]
    assert len(slept) == 8
    assert all(
        0 <= wait <= ceiling
        for wait, ceiling in zip(slept, ceilings, strict=True)
    )


async def test_retry_after_is_honoured_in_both_forms(slept: list[float]):
    when = email.utils.format_datetime(utcnow() + timedelta(seconds=4))
    client, _ = api_client(
        answer(429, {}, {"Retry-After": "2"}),
        answer(429, {}, {"Retry-After": when}),
        OK,
    )
    await get_card(client)

    assert slept[0] == 2.0
    assert 0 < slept[1] <= 4


async def test_a_retry_after_at_the_ceiling_is_waited_for(
    slept: list[float],
):
    client, _ = api_client(answer(429, {}, {"Retry-After": "8"}), OK)
    await get_card(client)
    assert slept == [8.0]


async def test_an_unreadable_retry_after_backs_off(slept: list[float]):
    client, _ = api_client(answer(429, {}, {"Retry-After": "soon"}), OK)
    await get_card(client)
    assert len(slept) == 1
    assert 0 <= slept[0] <= 0.5


async def test_a_retry_after_past_the_ceiling_raises_at_once(
    slept: list[float],
):
    client, transport = api_client(
        answer(429, {"error": "Slow"}, {"Retry-After": "3600"}),
    )
    with pytest.raises(RateLimitError) as caught:
        await get_card(client)

    assert caught.value.retry_after == 3600.0
    assert len(transport.calls) == 1
    assert slept == []


# ── Credit Cap ───────────────────────────────────────────────────────────────

async def test_after_the_cap_only_usage_is_sent():
    client, transport = api_client(
        answer(403, CAPPED), answer(body={"data": {"credits_remaining": 0}}),
    )
    with pytest.raises(CreditCapError):
        await get_card(client)
    with pytest.raises(CreditCapError):
        await get_card(client, "me1-2")
    assert len(transport.calls) == 1

    response = await client.send(client.account.usage_request())
    assert response.data == {"credits_remaining": 0}
    assert transport.last.path == USAGE_PATH


async def test_a_call_waiting_to_retry_stops_at_the_cap():
    # A real wait, long enough for the second answer to come first.
    client, transport = api_client(
        answer(429, {}, {"Retry-After": "0.05"}), answer(403, CAPPED),
    )
    results = await asyncio.gather(
        get_card(client), get_card(client, "me1-2"), return_exceptions=True,
    )
    assert [type(result) for result in results] == [CreditCapError] * 2
    # The retry of the first is refused by the answer to the second.
    assert len(transport.calls) == 2


async def test_a_plain_403_does_not_stop_later_requests():
    client, transport = api_client(answer(403, {"error": "Forbidden"}))
    for _ in range(2):
        with pytest.raises(AuthorizationError):
            await get_card(client)
    assert len(transport.calls) == 2


# ── Real HTTP ────────────────────────────────────────────────────────────────

async def test_a_card_is_read_over_a_real_socket():
    seen: list[tuple[str, str | None]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            seen.append((self.path, self.headers["X-Api-Key"]))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"data": {"id": "me1-1"}}')

        def log_message(self, *args: Any) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        config = ScrydexConfig(
            api_key = SENTINEL,
            team_id = "team-1",
            http    = {"base_url": f"http://127.0.0.1:{server.server_port}"},
        )
        async with ApiClient(config) as client:
            response = await get_card(client)
    finally:
        server.shutdown()
        server.server_close()

    assert response.data == {"id": "me1-1"}
    assert seen == [(PATH, SENTINEL)]
