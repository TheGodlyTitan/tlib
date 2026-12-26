from __future__ import annotations

from scrydex.clients import GameClient

from .namespace import GundamNamespace


__all__ = (
    "GundamClient",
)


class GundamClient(GameClient, GundamNamespace):
    """A client for Gundam alone, with `GundamNamespace`'s methods on it.

    Examples
    --------
    .. code-block:: python

        async with GundamClient() as client:
            card = await client.get_card("...")
    """
