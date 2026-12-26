from __future__ import annotations

from scrydex.clients import GameClient

from .namespace import LorcanaNamespace


__all__ = (
    "LorcanaClient",
)


class LorcanaClient(GameClient, LorcanaNamespace):
    """A client for Lorcana alone, with `LorcanaNamespace`'s methods on it.

    Examples
    --------
    .. code-block:: python

        async with LorcanaClient() as client:
            card = await client.get_card("...")
    """
