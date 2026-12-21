from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from api.analytics import ContentStats


__all__ = (
    "ContentAnalyticsEmbed",
)

LIMIT = 10
"""How many series the print breakdown shows before it is truncated."""


class ContentAnalyticsEmbed(Embed):
    """
    How big the catalog is, and how much of it players own.

    The catalog figures come from memory and the copy figures from the
    database, which is why they sit in separate fields. They are read
    together to answer one question: a print count that moved without the
    copies moving means the content sync landed and the catalog has not
    been rebuilt yet.
    """

    def __init__(
        self,
        icons: IconRegistry,
        stats: ContentStats,
    ) -> None:
        self._icons = icons
        self._stats = stats

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self._build_fields()

    def _build_description(self) -> str:
        counts = self._stats.catalog_counts

        return (
            "**```Content Analytics```**\n"
            + "\n".join(
                f"> - **{scope}:** `{count:,}`"
                for scope, count in counts.items()
            )
            + "\n> -# *Read from the catalog in memory, so a figure here "
            "lags the database until the catalog is rebuilt.*\n"
            "\n"
        )

    def _build_fields(self) -> None:
        self._add_copies()
        self._add_series()

    def _add_copies(self) -> None:
        stats  = self._stats
        copies = stats.copies
        graded = (
            "`0.0%`" if not copies
            else f"`{stats.graded_copies / copies * 100:.1f}%`"
        )

        self.add_field(
            name   = f"{self._icons.get_ui('cards')}   Copies Issued",
            value  = ">>> " + "\n".join([
                f"- **Owned:** `{copies:,}`",
                f"- **Graded:** `{stats.graded_copies:,}`  ·  {graded}",
            ]),
            inline = True,
        )

    def _add_series(self) -> None:
        per_series = self._stats.prints_per_series
        if not per_series:
            return

        ranked = list(per_series.items())[:LIMIT]
        lines  = [
            f"- **{name}:** `{count:,}`" for name, count in ranked
        ]
        if len(per_series) > LIMIT:
            lines.append(f"-# {len(per_series) - LIMIT} more not shown.")

        self.add_field(
            name   = f"{self._icons.get_ui('series')}   Prints Per Series",
            value  = ">>> " + "\n".join(lines),
            inline = True,
        )
