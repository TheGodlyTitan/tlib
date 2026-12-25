from __future__ import annotations

from scrydex.errors import (
    ConnectionFailedError,
    ScrydexException,
    APIError,
)
import scrydex


def test_it_carries_the_path_and_the_reason():
    error = ConnectionFailedError("/pokemon/v1/cards", "timed out")

    assert error.path == "/pokemon/v1/cards"
    assert error.reason == "timed out"
    assert error.status_code is None
    assert str(error) == "GET /pokemon/v1/cards got no response: timed out"


def test_it_is_an_exported_api_error():
    assert issubclass(ConnectionFailedError, APIError)
    assert issubclass(ConnectionFailedError, ScrydexException)
    assert scrydex.ConnectionFailedError is ConnectionFailedError
    assert "ConnectionFailedError" in scrydex.__all__
