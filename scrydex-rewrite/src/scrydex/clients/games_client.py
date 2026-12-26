from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.gundam import GundamNamespace
from scrydex.lorcana import LorcanaNamespace
from scrydex.mtg import MTGNamespace
from scrydex.one_piece import OnePieceNamespace
from scrydex.pokemon import PokemonNamespace
from scrydex.riftbound import RiftboundNamespace

from .base_client import BaseClient

if TYPE_CHECKING:
    from endpoint import AsyncTransport
    from scrydex.config import ScrydexConfig


__all__ = (
    "GamesClient",
)


class GamesClient(BaseClient):
    """Every game's namespace on one runtime, as attributes."""

    def __init__(
        self,
        config: ScrydexConfig | None = None,
        *,
        transport: AsyncTransport | None = None,
    ) -> None:
        super().__init__(config, transport=transport)
        self.pokemon   = PokemonNamespace(self._runtime)
        self.mtg       = MTGNamespace(self._runtime)
        self.lorcana   = LorcanaNamespace(self._runtime)
        self.one_piece = OnePieceNamespace(self._runtime)
        self.gundam    = GundamNamespace(self._runtime)
        self.riftbound = RiftboundNamespace(self._runtime)
