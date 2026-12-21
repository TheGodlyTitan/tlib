"""The transport block itself, which is the one piece of the harness that
costs money when it is wrong.

Everything under `tests/unit/` is offline, and both halves of that are
asserted here: that the real transport refuses to send, and that the
block sits low enough -- on the socket, not on `AsyncClient.send` -- to
leave a mocked transport answering.
"""
from __future__ import annotations
import asyncio

import httpx
import pytest

from scrydex.config import ScrydexConfig
from scrydex.api import ScrydexHTTP

from tests.unit.conftest import BlockedRequest


def _config() -> ScrydexConfig:
    return ScrydexConfig(
        api_key="unused", team_id="unused", storage={"enabled": False},
    )


def test_the_transport_refuses_to_send():
    async def attempt() -> None:
        http = ScrydexHTTP(_config())
        try:
            await http.get("/pokemon/v1/cards/me1-1")
        finally:
            await http.aclose()

    with pytest.raises(BlockedRequest, match="tried to send"):
        asyncio.run(attempt())


def test_a_mocked_transport_is_still_offline_and_still_answers():
    # The block sits on the socket, not on `AsyncClient.send`, so the
    # suites that answer with `httpx.MockTransport` go on working.
    http = ScrydexHTTP(
        _config(),
        transport = httpx.MockTransport(
            lambda _: httpx.Response(200, json={"data": {"id": "me1-1"}}),
        ),
    )

    async def ask() -> dict:
        try:
            return (await http.get("/pokemon/v1/cards/me1-1")).data
        finally:
            await http.aclose()

    assert asyncio.run(ask()) == {"id": "me1-1"}
