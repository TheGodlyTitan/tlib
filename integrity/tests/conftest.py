from __future__ import annotations

import os
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio

from scrydex import Scrydex
from scrydex.config import ScrydexConfig


@pytest.fixture(scope="session")
def config() -> ScrydexConfig:
    api_key = os.environ.get("SCRYDEX_API_KEY")
    team_id = os.environ.get("SCRYDEX_TEAM_ID")
    if not api_key or not team_id:
        pytest.skip("SCRYDEX_API_KEY and SCRYDEX_TEAM_ID must be set")
    return ScrydexConfig(api_key=api_key, team_id=team_id)


@pytest_asyncio.fixture
async def client(config: ScrydexConfig) -> AsyncIterator[Scrydex]:
    async with Scrydex(config=config) as client:
        yield client