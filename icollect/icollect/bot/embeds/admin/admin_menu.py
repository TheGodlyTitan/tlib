from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

from ..helpers import duration

if TYPE_CHECKING:
    from typing import Sequence
    from bot.icons import IconRegistry
    from bot.ui import LabelledOption
    from api.analytics import AccountStats
    from bot.admin import BotStats


__all__ = (
    "AdminMenuEmbed",
)


class AdminMenuEmbed(Embed):
    """
    The panel `/admin` opens on: process health, then the section list.

    Shows the health line rather than only a menu, because the first
    question an admin opening this has is almost always "is it up and is
    it healthy". Answering it here saves a navigation step for the common
    case.

    One figure on it is not free. The account count is a database read,
    and the view hands it over as None when that read failed, so a
    database outage renders `--` instead of making the one panel that
    reports the outage unopenable.

    Takes the sections rather than importing the enum, so this module
    stays clear of the admin cog. The page that opens the panel owns
    that vocabulary and hands it over.

    Why each section takes two lines
    --------------------------------
    Discord renders `-#` as subtext only at the start of a line, so the
    summary cannot follow the label on the same one. It sat there as
    literal `-#` characters until this was split.
    """

    def __init__(
        self,
        icons:    IconRegistry,
        stats:    BotStats,
        sections: Sequence[LabelledOption],
        accounts: AccountStats | None = None,
    ) -> None:
        self._icons    = icons
        self._stats    = stats
        self._sections = sections
        self._accounts = accounts

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self._build_fields()

    def _build_description(self) -> str:
        icons   = self._icons
        stats   = self._stats
        latency = (
            "`--`" if stats.latency_ms is None
            else f"`{stats.latency_ms:.0f}ms`"
        )
        accounts = (
            "`--`" if self._accounts is None
            else f"`{self._accounts.players:,}`"
        )

        return (
            "**```Control Panel```**\n"
            f"> - {icons.get_ui('clock_arrow_up')}  **Uptime:** "
            f"`{duration(stats.uptime_seconds)}`\n"
            f"> - {icons.get_ui('chart_column')}  **Latency:** "
            f"{latency}\n"
            f"> - {icons.get_ui('bot')}  **Shards:** "
            f"`{stats.shard_count}`\n"
            f"> - {icons.get_ui('boxes')}  **Guilds:** "
            f"`{stats.guild_count}`\n"
            f"> - {icons.get_ui('circle_user_round')}  **Accounts:** "
            f"{accounts}\n"
            "\n"
        )

    def _build_fields(self) -> None:
        warnings = self._warnings()
        if warnings:
            self.add_field(
                name  = f"{self._icons.get_ui('triangle_alert')}   Attention",
                value = ">>> " + "\n".join(warnings),
                inline = False,
            )

        self.add_field(
            name   = "​",
            value  = "**```Sections```**\n" + "\n".join(
                f"> - {self._icons.get_ui(section.icon)}  "
                f"**{section.label}**\n"
                f"> -# {section.summary}"
                for section in self._sections
            ),
            inline = False,
        )

    def _warnings(self) -> list[str]:
        """
        Name only the things that mean something is wrong.

        An empty pool is the one state here that breaks the game outright
        (a draw against it is refused), so it is surfaced rather than left
        to be noticed in a list of pool sizes.
        """
        lines: list[str] = []

        empty = self._stats.empty_pools
        if empty:
            lines.append(
                f"- **Empty pools:** `{', '.join(empty)}`. Draws from "
                "these are refused.",
            )

        disabled = [
            name for name, enabled in self._stats.extensions.items()
            if not enabled
        ]
        if disabled:
            lines.append(f"- **Disabled extensions:** `{', '.join(disabled)}`")

        return lines
