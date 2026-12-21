"""The account namespace: one free request, and the plan it names.

Offline: `FakeHTTP` answers the recorded reading, and
`tests/unit/conftest.py` blocks the socket either way. What the client
does with an allowance that names no plan is core/test_client.py's
subject; this is only the reading and the derivation.
"""
from __future__ import annotations
from types import SimpleNamespace

from scrydex.account import (
    AccountNamespace,
    Plan,
)
from scrydex.api import USAGE_PATH

from support.fakes import FakeHTTP
from support.cases import USAGE


def namespace(reading: dict | None = None) -> AccountNamespace:
    """The namespace on a transport answering the recorded reading."""
    return AccountNamespace(
        SimpleNamespace(
            _http = FakeHTTP(bodies={USAGE_PATH: reading or USAGE}),
        ),
    )


async def test_the_reading_comes_from_the_usage_endpoint():
    """Fetch the recorded allowance through the usage endpoint."""
    account = namespace()

    usage = await account.get_usage()

    assert account._client._http.paths == [USAGE_PATH]
    assert usage.monthly_credits == 5_000


async def test_the_allowance_resolves_to_its_plan():
    """Resolve the recorded allowance to Starter."""
    assert await namespace().resolve_plan() is Plan.STARTER


async def test_an_unrecognised_allowance_resolves_to_no_plan():
    """Resolve an allowance outside the known tiers to no plan."""
    # 7,500 fits no tier, and a guess would gate on the wrong one.
    account = namespace({**USAGE, "credits_remaining": 7_492})

    assert await account.resolve_plan() is None
