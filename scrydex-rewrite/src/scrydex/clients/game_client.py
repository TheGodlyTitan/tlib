from __future__ import annotations
from typing import TYPE_CHECKING

from .base_client import BaseClient

if TYPE_CHECKING:
    from endpoint import AsyncTransport
    from scrydex.config import ScrydexConfig


__all__ = (
    "GameClient",
)


class GameClient(BaseClient):
    """One game's namespace, on a runtime of its own.

    A game's client inherits this and then the game's namespace, which is
    where its methods get their types. Naming a namespace of any game here
    would hide those.
    """

    def __init__(
        self,
        config: ScrydexConfig | None = None,
        *,
        transport: AsyncTransport | None = None,
    ) -> None:
        BaseClient.__init__(self, config, transport=transport)
        # In a game's client, the class after `BaseClient` is the namespace.
        # Seen from here, it is `object`.
        super(BaseClient, self).__init__(
            self._runtime,  # type: ignore[call-arg]
        )
