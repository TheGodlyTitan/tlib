"""
The SDK provides limited clients for scopes of data to better
scope your project to the resources you need.
"""
from __future__ import annotations

from scrydex import (
    ScrydexConfig,
    LorcanaClient,
    PokemonClient,
    Scrydex,
)


async def unified_client() -> None:
    """
    The unified `Scrydex` client has access to ALL games.
    """

    async with Scrydex() as client:

        pokemon_card = await client.pokemon.get_card("base1-4")
        print(f"Retrieved Pokemon Card: {pokemon_card.name} (ID: {pokemon_card.id})")

        lorcana_card = await client.lorcana.get_card("FBL-242")
        print(f"Retrieved Lorcana Card: {lorcana_card.name} (ID: {lorcana_card.id})")


async def tcg_clients() -> None:
    """
    TCG clients have access to only there game endpoints.
    They work the same way as `Scrydex` does with configuration.
    """

    config = ScrydexConfig()

    async with PokemonClient(config) as client:
        card = await client.get_card("base1-1")
        print(f"Retrieved Pokemon Card: {card.name} (ID: {card.id})")

    # A Lorcana client is the same runtime with a Lorcana surface, and it
    # cannot reach a Pokemon endpoint at all.
    async with LorcanaClient(config) as client:
        card = await client.get_card("FBL-242")
        print(f"Retrieved Lorcana Card: {card.name} (ID: {card.id})")
