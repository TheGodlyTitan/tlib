from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from api.analytics import DatabaseStats


__all__ = (
    "DatabaseAnalyticsEmbed",
)

LIMIT = 15
"""How many tables the row-count list shows before it is truncated."""


class DatabaseAnalyticsEmbed(Embed):
    """
    What the database reports about its own storage.

    Renders a missing figure as `--` rather than zero. Only SQLite answers
    the page questions, and a page count of zero would read as an empty
    database rather than as a dialect that does not report one.

    Tables with no rows are listed
    ------------------------------
    An empty table is a fact worth seeing: a content sync that wrote no
    print sequences shows up here as a zero, and dropping the row would
    make it indistinguishable from a table that does not exist.
    """

    def __init__(
        self,
        icons: IconRegistry,
        stats: DatabaseStats,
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
        stats = self._stats
        size  = (
            "`--`" if stats.size_mb is None
            else f"`{stats.size_mb:.2f}MB`"
        )

        return (
            "**```Database Analytics```**\n"
            f"> - {self._icons.get_ui('database')}  **Dialect:** "
            f"`{stats.dialect}`\n"
            f"> - **Size:** {size}\n"
            f"> - **Rows:** `{stats.total_rows:,}`  ·  "
            f"**Tables:** `{len(stats.rows)}`\n"
            "\n"
        )

    def _build_fields(self) -> None:
        self._add_storage()
        self._add_rows()

    def _add_storage(self) -> None:
        stats = self._stats
        if stats.page_count is None:
            return

        lines = [
            f"- **Pages:** `{stats.page_count:,}`",
            f"- **Page size:** `{stats.page_size:,}` bytes",
            f"- **Free pages:** `{stats.free_pages or 0:,}`",
        ]
        if stats.journal_mode is not None:
            lines.append(f"- **Journal:** `{stats.journal_mode}`")

        self.add_field(
            name   = f"{self._icons.get_ui('database_zap')}   Storage",
            value  = ">>> " + "\n".join(lines),
            inline = True,
        )

    def _add_rows(self) -> None:
        rows = self._stats.rows
        if not rows:
            return

        ranked = list(rows.items())[:LIMIT]
        lines  = [
            f"- **{name}:** `{count:,}`" for name, count in ranked
        ]
        if len(rows) > LIMIT:
            lines.append(f"-# {len(rows) - LIMIT} more not shown.")

        self.add_field(
            name   = f"{self._icons.get_ui('database_search')}   Rows",
            value  = ">>> " + "\n".join(lines),
            inline = True,
        )
