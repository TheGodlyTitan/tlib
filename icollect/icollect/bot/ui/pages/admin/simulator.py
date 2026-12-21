from __future__ import annotations
from typing import TYPE_CHECKING

from discord import ButtonStyle

from bot.embeds import SimulatorEmbed

from .base import AdminPage
from ...buttons import ModalButton
from ...modals import SimulateModal
from ...types import AdminSection

if TYPE_CHECKING:
    from typing import Sequence
    from discord import Embed, ui
    from bot.icons import IconRegistry
    from api.analytics import SimulationResult
    from ..views.admin import AdminView


__all__ = (
    "SimulatorPage",
)


class SimulatorPage(AdminPage):
    """
    A dry run against the real pools, and its distribution.

    The modal is rebuilt on every render rather than held on the view,
    because a modal instance can only be sent once — reusing one after a
    run would open a dialog Discord has already closed.
    """

    ACTION_ROW = 1

    def __init__(
        self,
        view:     AdminView,
        icons:    IconRegistry,
        pool_ids: Sequence[str],
        result:   SimulationResult | None = None,
    ) -> None:
        super().__init__(view, icons, section=AdminSection.SIMULATOR)
        self._pool_ids = pool_ids
        self._result   = result

    def build_embed(self) -> Embed:
        return SimulatorEmbed(
            icons    = self._icons,
            pool_ids = self._pool_ids,
            result   = self._result,
        )

    def build_controls(self) -> list[ui.Item]:
        return [
            ModalButton(
                modal    = SimulateModal(
                    icons     = self._icons,
                    pool_ids  = self._pool_ids,
                    on_submit = self._view.simulate,
                ),
                emoji    = self._icons.get_ui("rotate_ccw"),
                label    = "Run Simulation" if self._result is None else "Run Again",
                style    = ButtonStyle.primary,
                row      = self.ACTION_ROW,
                disabled = not self._pool_ids,
            )
        ]
