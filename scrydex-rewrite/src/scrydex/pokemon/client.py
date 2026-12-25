from __future__ import annotations

from scrydex.clients import GameClient

from .namespace import PokemonNamespace


__all__ = (
    "PokemonClient",
)


class PokemonClient(GameClient, PokemonNamespace):
    """A client for Pokémon alone, with `PokemonNamespace`'s methods on it.

    Examples
    --------
    .. code-block:: python

        async with PokemonClient() as client:
            card = await client.get_card("base1-4")
    """
