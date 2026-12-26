from __future__ import annotations

from scrydex.clients import GameClient

from .namespace import RiftboundNamespace


__all__ = (
    "RiftboundClient",
)


class RiftboundClient(GameClient, RiftboundNamespace):
    """A client for Riftbound alone, with `RiftboundNamespace`'s methods on it.

    Examples
    --------
    .. code-block:: python

        async with RiftboundClient() as client:
            card = await client.get_card("...")
    """
