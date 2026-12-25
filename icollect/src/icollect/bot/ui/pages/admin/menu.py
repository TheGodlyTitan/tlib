from __future__ import annotations
from typing import TYPE_CHECKING

from bot.embeds import AdminMenuEmbed

from .base import AdminPage
from ...types import AdminSection

if TYPE_CHECKING:
    from discord import Embed
    from bot.icons import IconRegistry
    from api.analytics import AccountStats
    from bot.admin import BotStats
    from ..views.admin import AdminView


__all__ = (
    "AdminMenuPage",
)


class AdminMenuPage(AdminPage):
    """
    The control panel: health at a glance, and the way into everything
    else.

    The only page carrying the section select, and the only one with Close
    where every other has Back. There is nothing above it to go back to.
    """

    def __init__(
        self,
        view:     AdminView,
        icons:    IconRegistry,
        stats:    BotStats,
        accounts: AccountStats | None = None,
    ) -> None:
        super().__init__(view, icons, section=None)
        self._stats    = stats
        self._accounts = accounts

    def build_embed(self) -> Embed:
        return AdminMenuEmbed(
            icons    = self._icons,
            stats    = self._stats,
            sections = list(AdminSection),
            accounts = self._accounts,
        )
