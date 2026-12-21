from __future__ import annotations

from scrydex.core import TCGClient

from .namespace import GundamNamespace


__all__ = (
    "GundamClient",
)


class GundamClient(TCGClient, GundamNamespace):
    """Standalone Gundam client: this game's surface and nothing else.

    Both halves are `TCGClient`'s doing, which is where the shape is
    documented. ``Scrydex().gundam`` is the same `GundamNamespace`, bound to a
    runtime it shares with five other games.

    Parameters
    ----------
    config : `ScrydexConfig` | `None`
        Client settings. `None` reads them from the environment and the
        built-in defaults.

    Examples
    --------
    ```
    async with GundamClient() as client:
        card = await client.get_card("...")
    ```
    """

    NAMESPACE_BASE = GundamNamespace
