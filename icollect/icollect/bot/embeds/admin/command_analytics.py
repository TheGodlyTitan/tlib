from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from bot.admin import CommandStats


__all__ = (
    "CommandAnalyticsEmbed",
)

LIMIT = 15
"""How many commands the usage list shows before it is truncated."""


class CommandAnalyticsEmbed(Embed):
    """
    Which commands get used, counted since this process started.

    Says when the counting started rather than leaving it implied. The
    tally lives in memory on `BotClient`, so a figure read an hour after a
    deploy is an hour of usage and not the game's history; an admin
    comparing two numbers needs to know which window each covers.
    """

    def __init__(
        self,
        icons: IconRegistry,
        stats: CommandStats,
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
        since = (
            "`not ready`" if stats.since is None
            else utils.format_dt(stats.since, "R")
        )

        return (
            "**```Command Analytics```**\n"
            f"> - **Invocations:** `{stats.total:,}`\n"
            f"> - **Commands used:** `{len(stats.uses)}`\n"
            f"> - **Counting since:** {since}\n"
            "> -# *Counted in memory. A restart starts both figures "
            "over.*\n"
            "\n"
        )

    def _build_fields(self) -> None:
        uses = self._stats.uses
        if not uses:
            self.add_field(
                name  = "​",
                value = "> -# *No command has completed yet.*",
            )
            return

        ranked = list(uses.items())[:LIMIT]
        lines  = [
            f"- **/{name}:** `{count:,}`" for name, count in ranked
        ]
        if len(uses) > LIMIT:
            lines.append(f"-# {len(uses) - LIMIT} more not shown.")

        self.add_field(
            name   = f"{self._icons.get_ui('summary')}   Usage",
            value  = ">>> " + "\n".join(lines),
            inline = False,
        )
