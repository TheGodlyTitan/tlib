from __future__ import annotations

from scrydex.core import TCGClient

from .namespace import PokemonNamespace


__all__ = (
    "PokemonClient",
)


class PokemonClient(TCGClient, PokemonNamespace):
    """Standalone Pokemon client: this namespace's surface and nothing else.

    Both halves are `TCGClient`'s doing, which is where the shape is
    documented. ``Scrydex().pokemon`` is the same `PokemonNamespace`,
    bound to a runtime it shares with five other games.

    Parameters
    ----------
    config : `ScrydexConfig` | `None`
        Client settings. `None` reads them from the environment and the
        built-in defaults.

    Examples
    --------
    ```
    async with PokemonClient() as client:
        card = await client.get_card("...")
    ```
    """

    NAMESPACE_BASE = PokemonNamespace
