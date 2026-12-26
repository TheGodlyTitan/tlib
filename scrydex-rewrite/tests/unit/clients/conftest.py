"""One fake API for all six games, and clients that are always closed."""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from support.fake_api import FakeAPI
from support.games import GAMES

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from pathlib import Path
    from typing import Any
    from scrydex.clients import BaseClient


@pytest.fixture
def api() -> FakeAPI:
    served: dict[str, Any] = {}
    for game in GAMES:
        served |= game.served()
    return FakeAPI(served)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "clients.db"


@pytest.fixture
async def open_client(
    api: FakeAPI, db_path: Path,
) -> AsyncIterator[Callable[..., BaseClient]]:
    """Open clients of the fake API that share one database file."""
    opened: list[BaseClient] = []

    def open_client(client: type[BaseClient], **config: Any) -> BaseClient:
        config = {"storage": {"db_path": db_path}, **config}
        opened.append(api.client(client, **config))
        return opened[-1]

    yield open_client
    for client in opened:
        await client.close()
