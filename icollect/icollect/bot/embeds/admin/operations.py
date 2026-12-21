from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

if TYPE_CHECKING:
    from typing import Sequence
    from bot.icons import IconRegistry


__all__ = (
    "OperationsEmbed",
)


class OperationsEmbed(Embed):
    """
    The three startup stages, runnable against the live bot.

    Spells out the ordering between them, because the one mistake this
    panel makes easy is resyncing content and expecting the catalog to
    change: the sync writes rows, and the catalog in memory was built
    from the previous ones.
    """

    def __init__(
        self,
        icons:    IconRegistry,
        pool_ids: Sequence[str],
    ) -> None:
        self._icons    = icons
        self._pool_ids = pool_ids

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self._build_fields()

    def _build_description(self) -> str:
        return (
            "**```Operations```**\n"
            "> -# *Re-runs the stages startup runs, without a restart. "
            "Content, then catalog, then pools, in that order, because each "
            "reads what the one before it wrote.*\n"
            "\n"
        )

    def _build_fields(self) -> None:
        self.add_field(
            name   = f"{self._icons.get_ui('rotate_ccw')}   Tasks",
            value  = ">>> " + "\n".join([
                "- **Resync Content** — reads `data/content/**.yml` into the "
                "database. Does not touch the catalog in memory.",
                "- **Rebuild Catalog** — rebuilds the catalog from the "
                "database, and the pools from that catalog. Run this after "
                "a resync.",
                "- **Rebuild Pools** — re-runs the pool definitions against "
                "the current catalog. For re-authored weights or filters.",
                "- **Pool Report** — renders one pool's sets and prints "
                "tables and sends them to your DMs.",
            ]),
            inline = False,
        )

        if self._pool_ids:
            self.add_field(
                name   = f"{self._icons.get_ui('package_open')}   Pools",
                value  = "> " + "  ·  ".join(f"`{p}`" for p in self._pool_ids),
                inline = False,
            )
