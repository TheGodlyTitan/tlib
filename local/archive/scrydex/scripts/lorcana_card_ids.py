from __future__ import annotations

import asyncio
from pathlib import Path

from scrydex import Scrydex, ScrydexConfig

config = ScrydexConfig(
    storage={"db_path": "scrydex.db"}
)

OUTPUT = Path("lorcana_card_ids.txt")


async def lorcana_card_ids() -> None:
    async with Scrydex(config) as client:

        ids: list[str] = []

        async for card in client.lorcana.get_all_cards():
            ids.append(card.id)

    OUTPUT.write_text("\n".join(ids) + "\n", encoding="utf-8")
    print(f"Wrote {len(ids)} IDs to {OUTPUT.resolve()}")


if __name__ == "__main__":
    asyncio.run(lorcana_card_ids())