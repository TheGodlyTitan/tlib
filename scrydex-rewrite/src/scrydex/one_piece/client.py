from __future__ import annotations

from scrydex.clients import GameClient

from .namespace import OnePieceNamespace


__all__ = (
    "OnePieceClient",
)


class OnePieceClient(GameClient, OnePieceNamespace):
    """A client for One Piece alone, with `OnePieceNamespace`'s methods on it.

    Examples
    --------
    .. code-block:: python

        async with OnePieceClient() as client:
            card = await client.get_card("...")
    """
