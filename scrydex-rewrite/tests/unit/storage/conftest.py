from __future__ import annotations
from typing import TYPE_CHECKING

import pytest_asyncio

from scrydex.storage import ScrydexStorage

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path


@pytest_asyncio.fixture
async def storage(tmp_path: Path) -> AsyncIterator[ScrydexStorage]:
    """Yield an empty database, closed after the test."""
    store = ScrydexStorage(tmp_path / "test.db")
    yield store
    await store.close()
