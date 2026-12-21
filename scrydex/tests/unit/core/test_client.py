"""Startup: the credentials are proved and the plan is read, or nothing runs.

The usage endpoint is the one request the API serves for free, and it
answers both questions at once -- whether the key and team are accepted,
and which plan the account is on. So it is what entering a client does,
and what the request path falls back to on a client never opened as a
context manager. Neither is billed.

Offline throughout: `httpx.MockTransport` for the transport's own
reading of a 401, and `FakeHTTP` for everything above it.
"""
from __future__ import annotations

import httpx
import pytest

from scrydex.api import (
    ScrydexHTTP,
    USAGE_PATH,
)
from scrydex.core import BaseClient
from scrydex.config import ScrydexConfig
from scrydex.errors import AuthenticationError, UnknownPlanError
from scrydex.images import ImageClient
from scrydex.account import Plan
from scrydex.pokemon import PokemonNamespace

from support.fakes import FakeHTTP
from support.cases import USAGE


CARD_PATH = "/pokemon/v1/cards/base1-4"


def config(**overrides) -> ScrydexConfig:
    """A configuration that reads nothing from the environment."""
    return ScrydexConfig(
        api_key = "not-a-key",
        team_id = "not-a-team",
        storage = {"enabled": False},
        **overrides,
    )


def client(bodies: dict | None = None, **overrides) -> BaseClient:
    """A real client whose transport answers from recorded bodies."""
    built       = BaseClient(config(**overrides))
    built._http = FakeHTTP(bodies={USAGE_PATH: USAGE, **(bodies or {})})
    return built


# The transport's reading of a refusal


async def test_a_rejected_key_is_an_authentication_error():
    # 401 is the API saying the key or the team is wrong, and it does
    # not say which. It used to reach the caller as a bare httpx error.
    http = ScrydexHTTP(
        config(),
        transport = httpx.MockTransport(
            lambda request: httpx.Response(401, json={"error": "Unauthorized"}),
        ),
    )

    with pytest.raises(AuthenticationError) as raised:
        await http.get(USAGE_PATH)

    assert raised.value.status_code == 401
    assert raised.value.message == "Unauthorized"
    assert raised.value.path == USAGE_PATH
    await http.aclose()


# Entering a client


async def test_entering_reads_the_plan_and_asks_for_nothing_else():
    built = client()
    await _enter(built)
    assert built.plan is Plan.STARTER
    assert built._http.paths == [USAGE_PATH]


async def test_a_configured_plan_is_not_read_again():
    # The one reason to set `plan=`: an allowance table the account does
    # not fit, or a read worth skipping. Nothing is sent either way.
    built = client(plan=Plan.ENTERPRISE)
    await _enter(built)
    assert built.plan is Plan.ENTERPRISE
    assert built._http.paths == []


async def test_credentials_the_api_refuses_stop_the_client_opening():
    built = client()

    async def refuse(path, params=None):
        raise AuthenticationError(path, "Unauthorized")

    built._http.get = refuse

    with pytest.raises(AuthenticationError):
        await _enter(built)
    # `__aexit__` never runs on a context that was not entered, so the
    # transport and the database are closed on the way out of here.
    assert built._closed


async def test_an_allowance_matching_no_plan_stops_the_client_opening():
    # 7,500 fits no tier, so there is nothing to gate on -- and a
    # runtime that cannot gate cannot tell a withheld field from an
    # empty one.
    built = client({USAGE_PATH: {**USAGE, "credits_remaining": 7_492}})

    with pytest.raises(UnknownPlanError) as raised:
        await _enter(built)

    assert raised.value.monthly_credits == 7_500
    assert built.plan is None
    assert built._closed


# A client never opened as a context manager


async def test_nothing_reaches_the_api_before_the_plan_does():
    # No `async with`, so startup never ran -- the request path reads the
    # plan itself rather than sending a card request on credentials
    # nothing has checked.
    built     = client({CARD_PATH: {"id": "base1-4"}})
    namespace = PokemonNamespace(built)

    await namespace._request(CARD_PATH)

    assert built._http.paths == [USAGE_PATH, CARD_PATH]
    assert built.plan is Plan.STARTER
    await built.close()


async def test_the_plan_is_read_once_per_client():
    built     = client({CARD_PATH: {"id": "base1-4"}})
    namespace = PokemonNamespace(built)

    await namespace._request(CARD_PATH, {"page": 1})
    await namespace._request(CARD_PATH, {"page": 2})

    # One reading, however many requests follow it.
    assert built._http.paths == [USAGE_PATH, CARD_PATH, CARD_PATH]
    await built.close()


# The image client, which is built only if it is asked for


async def test_the_image_client_is_not_built_until_it_is_touched():
    built = client()

    # Nothing in the constructor opens the second session or makes the
    # cache folder: the property is what does, on first read.
    assert "images" not in vars(built)
    assert isinstance(built.images, ImageClient)
    assert built.images is vars(built)["images"]

    images = built.images
    await built.close()
    assert images._session.is_closed, "a built image session should be closed"


async def test_closing_an_untouched_client_does_not_build_one():
    built = client()

    await built.close()

    # `close` reads `vars(self)`; reading the property would have built
    # an image client for the sole purpose of closing it.
    assert "images" not in vars(built)


async def _enter(built: BaseClient) -> None:
    """Enter and leave, which is startup and nothing else."""
    async with built:
        pass
