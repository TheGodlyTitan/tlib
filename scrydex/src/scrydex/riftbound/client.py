from __future__ import annotations

from scrydex.core import TCGClient

from .namespace import RiftboundNamespace


__all__ = (
    "RiftboundClient",
)


class RiftboundClient(TCGClient, RiftboundNamespace):
    """Standalone Riftbound client: this namespace's surface and nothing else.

    Both halves are `TCGClient`'s doing, which is where the shape is
    documented. ``Scrydex().riftbound`` is the same `RiftboundNamespace`,
    bound to a runtime it shares with five other games.

    Parameters
    ----------
    config : `ScrydexConfig` | `None`
        Client settings. `None` reads them from the environment and the
        built-in defaults.

    Examples
    --------
    ```
    async with RiftboundClient() as client:
        card = await client.get_card("...")
    ```
    """

    NAMESPACE_BASE = RiftboundNamespace
