from __future__ import annotations

from scrydex.clients import GameClient

from .namespace import MTGNamespace


__all__ = (
    "MTGClient",
)


class MTGClient(GameClient, MTGNamespace):
    """A client for Magic alone, with `MTGNamespace`'s methods on it.

    Examples
    --------
    .. code-block:: python

        async with MTGClient() as client:
            card = await client.get_card("...")
    """
