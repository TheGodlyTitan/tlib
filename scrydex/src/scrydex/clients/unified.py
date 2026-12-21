"""The client that holds every namespace behind one runtime."""
from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.core import BaseClient
from scrydex.riftbound import RiftboundNamespace
from scrydex.one_piece import OnePieceNamespace
from scrydex.lorcana import LorcanaNamespace
from scrydex.pokemon import PokemonNamespace
from scrydex.gundam import GundamNamespace
from scrydex.mtg import MTGNamespace

if TYPE_CHECKING:
    from scrydex.config import ScrydexConfig


__all__ = (
    "Scrydex",
)


class Scrydex(BaseClient):
    """Every namespace behind one config, session and storage.

    Each namespace is the same class a standalone client is built from,
    so ``client.pokemon`` and ``PokemonClient()`` answer the same calls.

    Parameters
    ----------
    config : `ScrydexConfig` | `None`
        Client settings. `None` reads them from the environment and the
        built-in defaults.

    Examples
    --------
    ```
    async with Scrydex() as client:
        card = await client.pokemon.get_card("me1-1")
    ```
    """

    def __init__(self, config: ScrydexConfig | None = None) -> None:
        super().__init__(config)
        self.pokemon   = PokemonNamespace(self)
        self.lorcana   = LorcanaNamespace(self)
        self.riftbound = RiftboundNamespace(self)
        self.gundam    = GundamNamespace(self)
        self.one_piece = OnePieceNamespace(self)
        self.mtg       = MTGNamespace(self)
