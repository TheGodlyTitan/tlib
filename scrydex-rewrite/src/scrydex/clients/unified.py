from __future__ import annotations

from .games_client import GamesClient


__all__ = (
    "Scrydex",
)


class Scrydex(GamesClient):
    """Every game behind one configuration, session and database.

    ``client.pokemon`` answers the same calls as a `PokemonClient`, and the
    other games likewise.

    Examples
    --------
    .. code-block:: python

        async with Scrydex() as client:
            card = await client.pokemon.get_card("me1-1")
    """
