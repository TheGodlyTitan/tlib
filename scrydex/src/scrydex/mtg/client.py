from __future__ import annotations

from scrydex.core import TCGClient

from .namespace import MTGNamespace


__all__ = (
    "MTGClient",
)


class MTGClient(TCGClient, MTGNamespace):
    """Standalone Magic client: this game's surface and nothing
    else.

    Both halves are `TCGClient`'s doing, which is where the shape is
    documented. ``Scrydex().mtg`` is the same `MTGNamespace`, bound to a
    runtime it shares with five other games.

    Parameters
    ----------
    config : `ScrydexConfig` | `None`
        Client settings. `None` reads them from the environment and the
        built-in defaults.

    Examples
    --------
    ```
    async with MTGClient() as client:
        card = await client.get_card("...")
    ```
    """

    NAMESPACE_BASE = MTGNamespace
