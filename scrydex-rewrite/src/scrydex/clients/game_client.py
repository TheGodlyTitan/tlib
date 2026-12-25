from __future__ import annotations
from typing import TYPE_CHECKING, Any

from scrydex.resources import Namespace

from .base_client import BaseClient

if TYPE_CHECKING:
    from endpoint import AsyncTransport
    from scrydex.config import ScrydexConfig


__all__ = (
    "GameClient",
)


class GameClient(BaseClient, Namespace[Any, Any]):
    """One game's namespace, on a runtime of its own.

    A game's client inherits this and then the game's namespace.
    """

    def __init__(
        self,
        config: ScrydexConfig | None = None,
        *,
        transport: AsyncTransport | None = None,
    ) -> None:
        BaseClient.__init__(self, config, transport=transport)
        # The next class after `BaseClient` is the game's own namespace.
        super(BaseClient, self).__init__(self._runtime)
