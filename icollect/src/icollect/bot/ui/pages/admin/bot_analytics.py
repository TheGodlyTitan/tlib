from __future__ import annotations
from typing import TYPE_CHECKING

from bot.embeds import BotAnalyticsEmbed

from .base import AdminPage
from ...types import AdminSection

if TYPE_CHECKING:
    from discord import Embed
    from bot.icons import IconRegistry
    from bot.admin import BotStats
    from ..views.admin import AdminView


__all__ = (
    "BotAnalyticsPage",
)


class BotAnalyticsPage(AdminPage):
    """
    Process health. Read-only — everything here is changed elsewhere.
    """

    def __init__(
        self,
        view:  AdminView,
        icons: IconRegistry,
        stats: BotStats,
    ) -> None:
        super().__init__(view, icons, section=AdminSection.BOT)
        self._stats = stats

    def build_embed(self) -> Embed:
        return BotAnalyticsEmbed(icons=self._icons, stats=self._stats)
