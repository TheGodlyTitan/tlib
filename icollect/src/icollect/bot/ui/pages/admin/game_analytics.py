from __future__ import annotations
from typing import TYPE_CHECKING

from bot.embeds import GameAnalyticsEmbed
from ...selects import LabelledSelect

from ...types import AdminSection, AnalyticsScope
from .base import AdminPage

if TYPE_CHECKING:
    from discord import Embed, ui
    from bot.icons import IconRegistry
    from ..views.admin import AdminView


__all__ = (
    "GameAnalyticsPage",
)


class GameAnalyticsPage(AdminPage):
    """
    The hub the analytics scopes hang off. Carries no figures.

    Reads nothing, so Refresh on it is a no-op and opening it costs no
    query. Everything it used to show moved into the scope it belongs to,
    which is what stopped the circulation lookup from paying for the draw
    tallies.
    """

    SELECT_ROW = 1

    def __init__(
        self,
        view:  AdminView,
        icons: IconRegistry,
    ) -> None:
        super().__init__(view, icons, section=AdminSection.GAME)

    def build_embed(self) -> Embed:
        return GameAnalyticsEmbed(
            icons  = self._icons,
            scopes = list(AnalyticsScope),
        )

    def build_controls(self) -> list[ui.Item]:
        return [
            LabelledSelect(
                icons       = self._icons,
                rows        = list(AnalyticsScope),
                on_click    = self._view.go_scope,
                placeholder = "Pick an analytics scope...",
                row         = self.SELECT_ROW,
            ),
        ]
