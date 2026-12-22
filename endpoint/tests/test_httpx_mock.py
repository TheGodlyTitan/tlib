"""Covers the clients the HTTPX transports accept."""
from __future__ import annotations

import httpx2
import pytest

from endpoint import (
    AsyncHTTPXTransport,
    ConfigurationError,
    HTTPXTransport,
)


@pytest.mark.parametrize("transport, client", [
    (HTTPXTransport, httpx2.AsyncClient),
    (AsyncHTTPXTransport, httpx2.Client),
    (HTTPXTransport, object),
    (AsyncHTTPXTransport, object),
])
def test_a_client_of_another_kind_is_refused(transport, client):
    """Its errors and its log would reach the caller untouched."""
    with pytest.raises(ConfigurationError, match=client.__name__):
        transport(client())
