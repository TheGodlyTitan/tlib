"""
Retrieving different records from the API.

Every retrieval is a `get_`. Where it comes from is the SDK's business:
the local database when it holds what you asked for, the API when it
does not. `sync_cards` is how you insist on the API.
"""

from __future__ import annotations

import asyncio

from scrydex import (
    ScrydexConfig,
    Scrydex,
)


EXAMPLE_CONFIG = {
    "api_key": "YOUR_API_KEY",
    "team_id": "YOUR_TEAM_ID",
}


config = ScrydexConfig.from_dict(EXAMPLE_CONFIG)


async def main() -> None:

    # Optional: Load config from a json file
    # Otherwise it will use .env to load the required
    # API Key & Team ID.
    config = ScrydexConfig.from_json("config.json")

    async with Scrydex(config) as client:

        # Getting: the local database first, the API when the database
        # has nothing to answer with. The first call for a card pays a
        # credit; the second is free.
        card = await client.pokemon.get_card("me2-125")
        print(f"Card: {card.name} (ID: {card.id})")

        # [Note]: a card carries its whole expansion, so the expansion
        # above is already stored and this costs nothing. It does not
        # work the other way around.
        expansion = await client.pokemon.get_expansion("me2")
        print(f"Expansion: {expansion.name} (ID: {expansion.id})")

        # Syncing: prices move, and a stored card does not.
        # `sync_cards` passes over what is stored and buys again,
        # overwriting the rows with what came back. One credit per card,
        # every time -- which is why it is its own call and not
        # something `get_card` can be asked for. It returns a count, not
        # the card; the `get_card` after it reads the new row for free.
        # See 12_syncing_data.py.
        await client.pokemon.sync_cards(card_id="me1-1")
        card = await client.pokemon.get_card("me1-1")
        print(f"Synced: {card.name} (ID: {card.id})")

        # Prefer `entity_ttl_seconds` in the configuration to say this
        # once rather than at every call: rows older than the TTL are
        # passed over and bought again on their own.

if __name__ == "__main__":
    asyncio.run(main())