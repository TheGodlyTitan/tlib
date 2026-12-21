from __future__ import annotations
from typing import TYPE_CHECKING

from bot.embeds import (
    CommandAnalyticsEmbed,
    DatabaseAnalyticsEmbed,
    AccountAnalyticsEmbed,
    EconomyAnalyticsEmbed,
    ContentAnalyticsEmbed,
    DrawAnalyticsEmbed,
)

from .base import AdminPage
from ...types import (
    AdminSection,
    AnalyticsScope,
)

if TYPE_CHECKING:
    from discord import Embed
    from bot.icons import IconRegistry
    from bot.admin import AnalyticsSnapshot
    from ..views.admin import AdminView


__all__ = (
    "AnalyticsScopePage",
)

EMBEDS = {
    AnalyticsScope.COMMANDS: CommandAnalyticsEmbed,
    AnalyticsScope.DATABASE: DatabaseAnalyticsEmbed,
    AnalyticsScope.ACCOUNTS: AccountAnalyticsEmbed,
    AnalyticsScope.ECONOMY:  EconomyAnalyticsEmbed,
    AnalyticsScope.CONTENT:  ContentAnalyticsEmbed,
    AnalyticsScope.DRAWS:    DrawAnalyticsEmbed,
}
"""The embed each scope renders through. Every one takes `(icons, stats)`."""


class AnalyticsScopePage(AdminPage):
    """
    One analytics scope, whichever was chosen on the hub.

    One page for all six rather than six near-identical ones. Each scope
    differs only in the embed it renders and the snapshot the view loaded
    for it, and every one of those embeds takes the same two arguments, so
    the difference is a table lookup rather than a class.

    Read-only, like the scope embeds it renders. Refresh re-runs whichever
    aggregate the scope needs, and Back returns to the hub rather than to
    the control panel.
    """

    def __init__(
        self,
        view:  AdminView,
        icons: IconRegistry,
        scope: AnalyticsScope,
        stats: AnalyticsSnapshot,
    ) -> None:
        super().__init__(view, icons, section=AdminSection.GAME)
        self._scope = scope
        self._stats = stats

    def build_embed(self) -> Embed:
        return EMBEDS[self._scope](icons=self._icons, stats=self._stats)
