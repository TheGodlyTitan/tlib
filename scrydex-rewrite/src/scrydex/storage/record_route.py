from __future__ import annotations
from typing import Self
from dataclasses import dataclass

from scrydex.api import ApiPath
from scrydex.lib import TCG

from .tables import PRODUCT_GAMES, table_prefix


__all__ = (
    "RecordRoute",
)


KINDS = {
    "cards":      "cards",
    "expansions": "expansions",
    "sealed":     "products",
}
"""The resource segment of a path, and the kind of row its records are."""


@dataclass(frozen=True, slots=True)
class RecordRoute:
    """Which table the records answered by a path are rows in.

    Attributes
    ----------
    kind : `str`
        ``"cards"``, ``"expansions"`` or ``"products"``.
    """

    tcg:  TCG
    kind: str

    @property
    def prefix(self) -> str:
        """What the game's tables are named with."""
        return table_prefix(self.tcg)

    @property
    def table(self) -> str:
        """The table's name."""
        return f"{self.prefix}_{self.kind}"

    @classmethod
    def of(cls, tcg: str, resource: str) -> Self | None:
        """Return the route of one resource of a game.

        `None` means its records are not rows here, as with account usage
        and listings. Such a body must be left alone.
        """
        kind = KINDS.get(resource)
        if kind is None or tcg not in TCG:
            return None
        game = TCG(tcg)
        if kind == "products" and game not in PRODUCT_GAMES:
            return None
        return cls(game, kind)

    @classmethod
    def of_path(cls, path: ApiPath) -> Self | None:
        """Return the route of a parsed path, as `of` does."""
        return cls.of(path.tcg, path.resource)
