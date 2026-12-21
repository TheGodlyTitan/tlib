from __future__ import annotations

from scrydex.core import TCGClient

from .namespace import OnePieceNamespace


__all__ = (
    "OnePieceClient",
)


class OnePieceClient(TCGClient, OnePieceNamespace):
    """Standalone One Piece client: this game's surface and nothing else.

    Both halves are `TCGClient`'s doing, which is where the shape is
    documented. ``Scrydex().one_piece`` is the same `OnePieceNamespace`,
    bound to a runtime it shares with five other namespaces.

    Parameters
    ----------
    config : `ScrydexConfig` | `None`
        Client settings. `None` reads them from the environment and the
        built-in defaults.

    Examples
    --------
    ```
    async with OnePieceClient() as client:
        card = await client.get_card("...")
    ```
    """

    NAMESPACE_BASE = OnePieceNamespace
