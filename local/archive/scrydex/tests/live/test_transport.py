"""Exit criterion 1 of stage 3, demonstrated rather than reasoned about.

Run by hand, by the owner, once:

    pytest -m live --live --credits 8

**Read the credit cap on the Scrydex website first.** Under an active cap
every request here returns `CREDIT_CAP_HIT` and the run proves nothing; the
usage endpoint cannot tell you, because it reported 4,998 remaining while
the cap refused everything (usage.md).

Each test declares attempts × cost, not requests × cost: `max_retries`
defaults to 3, whether a 5xx bills is still an open question, and a
transient failure inside the 404 would retry. So the declaration is 4 and
the expected spend is 1. The authentication half is free —
api-endpoints.md records `GET /account/v1/usage` as costing no credit — so
the credentials, the headers and the base URL are proved for nothing.

Stage 9 added the rejection half of the coverage table's authentication
row, and the credit ledger that checks each declaration above against what
the session actually sent.
"""

from __future__ import annotations

import pytest

from scrydex_v1 import errors
from scrydex_v1.config import ScrydexConfig
from scrydex_v1.http import HTTPClient

pytestmark = pytest.mark.anyio


@pytest.fixture
async def transport():
    """A real transport from the ambient credentials. No cache, no limiter."""
    config = ScrydexConfig.resolve()
    async with HTTPClient(config) as client:
        yield client


@pytest.mark.live(credits=0)
async def test_an_authenticated_request_succeeds(transport) -> None:
    body = await transport.get("/account/v1/usage")
    assert "credits_remaining" in body


@pytest.mark.live(credits=4)
async def test_an_unknown_id_raises_not_found(transport) -> None:
    with pytest.raises(errors.NotFoundError) as caught:
        await transport.get("/pokemon/v1/cards/does-not-exist-00000")
    assert caught.value.status_code == 404
    # The API's own message, whatever it says, rather than a fixed string.
    assert str(caught.value) != "GET /pokemon/v1/cards/does-not-exist-00000: 404"


BAD_KEY = "not-a-key-00000000000000000000000000000000"


@pytest.mark.live(credits=4)
async def test_a_rejected_credential_raises_and_leaks_nothing() -> None:
    """The other half of the authentication row: fails as expected.

    Which status a bad key returns is an API fact nobody here has
    measured, and 401 and 403 are both plausible — Scrydex gates by key
    and by team. So the assertion is the one thing that matters either
    way: the request was refused rather than served, and the refusal is
    an ``APIError`` the caller can catch. Whichever arrives, this run is
    what records it.

    The team id is the real one, so only one credential is wrong. The
    declaration is 4 for the same reason as above and the expected spend
    is 1: usage.md measured a 4xx as billing.
    """
    real = ScrydexConfig.resolve()
    config = ScrydexConfig.resolve(api_key=BAD_KEY, team_id=real.team_id)
    async with HTTPClient(config) as client:
        with pytest.raises(
            (errors.AuthenticationError, errors.AuthorizationError)
        ) as caught:
            await client.get("/pokemon/v1/cards/me2-125")
    assert caught.value.status_code in (401, 403)
    # errors.md: no credential reaches a message, a log or an exception.
    assert BAD_KEY not in str(caught.value)
    assert real.team_id not in str(caught.value)
