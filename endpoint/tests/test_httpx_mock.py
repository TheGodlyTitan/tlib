"""Covers clients tested through HTTPX's own mock transport."""
from __future__ import annotations
import asyncio

import httpx2
import pytest

from endpoint import (
    AsyncHTTPXTransport,
    ConfigurationError,
    HTTPXTransport,
    AsyncClient,
    Client,
)


@pytest.mark.parametrize("build", [
    lambda: httpx2.Response(200, json={"id": 1}),
    lambda: httpx2.Response(200, stream=httpx2.ByteStream(b'{"id": 1}')),
])
def test_an_answer_httpx_never_timed_is_read(build):
    mock = httpx2.MockTransport(lambda request: build())

    class Api(Client):
        HOST = "https://api.test"

    api = Api(transport=HTTPXTransport(httpx2.Client(transport=mock)))
    assert api.request("GET", "/", dict) == {"id": 1}

    class AsyncApi(AsyncClient):
        HOST = "https://api.test"

    client = httpx2.AsyncClient(transport=mock)
    aio    = AsyncApi(transport=AsyncHTTPXTransport(client))
    assert asyncio.run(aio.request("GET", "/", dict)) == {"id": 1}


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
