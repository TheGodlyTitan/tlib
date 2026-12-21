from __future__ import annotations
from typing import TYPE_CHECKING

from discord import ButtonStyle

from bot.embeds import OperationsEmbed

from .base import AdminPage
from ...types import AdminSection
from ...selects import PoolSelect

if TYPE_CHECKING:
    from typing import Sequence
    from discord import Embed, ui
    from bot.icons import IconRegistry
    from ..views.admin import AdminView


__all__ = (
    "OperationsPage",
)


class OperationsPage(AdminPage):
    """
    The startup stages, runnable on demand.

    The three rebuild buttons are ordered as the pipeline runs them
    (content, catalog, pools), because that is the order they have to be
    run in for a content change to reach players, and a row of buttons
    is read left to right.
    """

    POOL_ROW   = 1
    ACTION_ROW = 2

    def __init__(
        self,
        view:     AdminView,
        icons:    IconRegistry,
        pool_ids: Sequence[str],
    ) -> None:
        super().__init__(view, icons, section=AdminSection.OPERATIONS)
        self._pool_ids = pool_ids

    def build_embed(self) -> Embed:
        return OperationsEmbed(icons=self._icons, pool_ids=self._pool_ids)

    def build_controls(self) -> list[ui.Item]:
        return [
            PoolSelect(
                icons       = self._icons,
                rows        = self._pool_ids,
                on_click    = self._view.report_pool,
                placeholder = "Write a pool report...",
                row         = self.POOL_ROW,
            ),
            self._button(
                "Resync Content",
                "book_open_text",
                self._view.sync_content,
                self.ACTION_ROW,
            ),
            self._button(
                "Rebuild Catalog",
                "book_image",
                self._view.rebuild_catalog,
                self.ACTION_ROW,
                style = ButtonStyle.primary,
            ),
            self._button(
                "Rebuild Pools",
                "package_open",
                self._view.rebuild_pools,
                self.ACTION_ROW,
            ),
            self._button(
                "Rebuild Icons",
                "image_plus",
                self._view.rebuild_icons,
                self.ACTION_ROW,
            ),
        ]
