"""Build a `ScrydexConfig`, and save one to a file.

Set ``SCRYDEX_API_KEY`` and ``SCRYDEX_TEAM_ID`` first. Writes
``scrydex.json`` and ``scrydex.schema.json`` in the working directory.
"""
from __future__ import annotations
from datetime import timedelta
import asyncio

from scrydex import Plan, Scrydex, ScrydexConfig


async def main() -> None:
    # The credentials come from the environment. Everything else has a default.
    config = ScrydexConfig(
        storage = {"entity_ttl": timedelta(days=1)},
        http    = {"timeout": 30},
    )

    # Secrets are written as null, so the file is safe to share.
    config.generate_json("scrydex.json", overwrite=True)

    # Keyword values win over the file, and merge into a section.
    config = ScrydexConfig.from_json("scrydex.json", http={"max_retries": 1})
    print(f"timeout {config.http.timeout}, TTL {config.storage.entity_ttl}")

    # Pass `plan=` to skip the free read that works it out.
    print(f"Growth gives {Plan.GROWTH.monthly_credits} credits a month")

    async with Scrydex(config) as client:
        print(f"Running on the {client.plan} plan")


if __name__ == "__main__":
    asyncio.run(main())
