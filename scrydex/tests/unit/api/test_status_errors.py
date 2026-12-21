from __future__ import annotations
import asyncio

import httpx
import pytest

from scrydex.errors import (
    APIError,
    AuthorizationError,
    CreditCapError,
    NotFoundError,
    ServerError,
)
from scrydex.config import ScrydexConfig
from scrydex.api import ScrydexHTTP, path_parts


MISSING_PATH   = "/pokemon/v1/cards/does-not-exist"
FORBIDDEN_PATH = "/pokemon/v1/cards"
SERVER_PATH    = "/magicthegathering/v1/cards"


def _http(response: httpx.Response) -> ScrydexHTTP:
    return ScrydexHTTP(
        ScrydexConfig(api_key="k", team_id="t", storage={"enabled": False}),
        transport = httpx.MockTransport(lambda _: response),
    )


def test_404_raises_not_found_naming_the_resource():
    """Check that a 404 names the missing resource and ID."""
    http = _http(httpx.Response(404, json={"error": "Card not found"}))

    with pytest.raises(NotFoundError) as caught:
        asyncio.run(http.get(MISSING_PATH))

    error = caught.value
    assert isinstance(error, APIError)
    assert error.status_code == 404
    assert (error.tcg, error.resource, error.id) == (
        "pokemon", "cards", "does-not-exist",
    )
    assert str(error) == "No pokemon cards found with ID 'does-not-exist'"


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/pokemon/v1/cards/me1-1",              ("pokemon", "cards", "me1-1")),
        ("/pokemon/v1/expansions/me1/cards",     ("pokemon", "cards", "me1")),
        (
            "/magicthegathering/v1/cards",
            ("magicthegathering", "cards", ""),
        ),
    ],
)
def test_path_parts_reads_the_tcg_resource_and_id(path, expected):
    """Check path parsing for a record, nested resource and collection."""
    assert path_parts(path) == expected


def test_403_carries_the_api_message_and_reason_code():
    """Check the status, path, message and reason code of a capped 403."""
    body = {
        "error": {"message": "Credit cap reached.", "code": "CREDIT_CAP_HIT"},
    }
    http = _http(httpx.Response(403, json=body))

    with pytest.raises(CreditCapError) as caught:
        asyncio.run(http.get(FORBIDDEN_PATH))

    error = caught.value
    assert error.path == FORBIDDEN_PATH
    assert error.message == "Credit cap reached."
    assert error.code == "CREDIT_CAP_HIT"
    assert error.status_code == 403
    assert str(error) == (
        f"GET {FORBIDDEN_PATH} -> 403: CREDIT_CAP_HIT: Credit cap reached."
    )
    assert isinstance(error, APIError)


def test_403_without_a_code_still_reports_the_message():
    """Check that a plain 403 keeps its message and has an empty code."""
    http = _http(httpx.Response(403, json={"error": "Forbidden"}))

    with pytest.raises(AuthorizationError) as caught:
        asyncio.run(http.get(FORBIDDEN_PATH))

    assert caught.value.code == ""
    assert not isinstance(caught.value, CreditCapError)
    assert str(caught.value) == f"GET {FORBIDDEN_PATH} -> 403: Forbidden"


@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_5xx_raises_server_error_carrying_the_status(status):
    """Check that 5xx errors retain the response status and text."""
    http = _http(httpx.Response(status, text="Gateway Timeout"))

    with pytest.raises(ServerError) as caught:
        asyncio.run(
            http.get(SERVER_PATH, params={"page": 682, "page_size": 100}),
        )

    error = caught.value
    assert error.path == SERVER_PATH
    assert error.status_code == status
    assert error.message == "Gateway Timeout"
    assert str(error) == f"GET {SERVER_PATH} -> {status}: Gateway Timeout"
    assert isinstance(error, APIError)


def test_5xx_does_not_leak_the_httpx_exception():
    """Check that a gateway timeout status maps to an SDK server error."""
    http = _http(httpx.Response(504, text="nope"))

    with pytest.raises(ServerError):
        asyncio.run(http.get(SERVER_PATH))
