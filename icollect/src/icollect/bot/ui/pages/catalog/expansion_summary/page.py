from __future__ import annotations
from typing import TYPE_CHECKING

from ....buttons import BackButton
from ...base import Page

from .embed import ExpansionSummaryEmbed

if TYPE_CHECKING:
    import discord
    from bot.icons import IconRegistry
    from api.content import Expansion
    from ....views.catalog import CatalogView


__all__ = (
    "ExpansionSummaryPage",
)


class ExpansionSummaryPage(Page):
    """
    One expansion in full, with a back button to its card list.

    Components
    ----------
    `BackButton`
    """

    def __init__(
        self,
        view:      CatalogView,
        icons:     IconRegistry,
        expansion: Expansion,
    ) -> None:
        self._view      = view
        self._icons     = icons
        self._expansion = expansion

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return ExpansionSummaryEmbed(
            icons     = self._icons,
            expansion = self._expansion,
        )

    def build_items(self) -> list[discord.ui.Item]:
        return [
            BackButton(
                icons    = self._icons,
                on_click = self._view.go_card_catalog,
            ),
        ]
