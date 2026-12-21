from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from api.analytics import AccountStats


__all__ = (
    "AccountAnalyticsEmbed",
)


class AccountAnalyticsEmbed(Embed):
    """
    How many accounts exist, in each of the three states.

    Bans are counted separately from the other two rather than summed into
    a total. A ban is recorded against the Discord ID with no foreign key
    to `players`, so a banned ID may or may not have an account row and
    adding the figures would double-count the ones that do.
    """

    def __init__(
        self,
        icons: IconRegistry,
        stats: AccountStats,
    ) -> None:
        self._icons = icons
        self._stats = stats

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

    def _build_description(self) -> str:
        icons = self._icons
        stats = self._stats

        return (
            "**```Account Analytics```**\n"
            f"> - {icons.get_ui('circle_user_round')}  **Active:** "
            f"`{stats.players:,}`\n"
            f"> - {icons.get_ui('trash')}  **Deleted:** "
            f"`{stats.deleted:,}`\n"
            f"> - {icons.get_ui('shield_ban')}  **Banned:** "
            f"`{stats.banned:,}`\n"
            f"> - **Rows held:** `{stats.total:,}`\n"
            "> -# *Deleted accounts are restorable until the retention "
            "sweep purges them. Bans are counted against the Discord ID, "
            "so a banned ID need not have an account row.*\n"
        )
