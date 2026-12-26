"""Which marks concern which cards."""
from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.account import Feature
from scrydex.storage import ScrydexStorage

if TYPE_CHECKING:
    from pathlib import Path


async def test_a_mark_concerns_one_game(tmp_path: Path):
    storage = ScrydexStorage(tmp_path / "marks.db")
    try:
        async with storage.transaction():
            await storage.marks.add("pokemon", ["set-1"], Feature.RAW_PRICES)
            await storage.marks.add("lorcana", ["set-2"], Feature.RAW_PRICES)
        assert await storage.marks.since("pokemon", 0) == [
            ("set-1", Feature.RAW_PRICES),
        ]
        assert await storage.marks.since("pokemon", 1) == []
    finally:
        await storage.close()
