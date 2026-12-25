from __future__ import annotations
from typing import TYPE_CHECKING

from bot.embeds import ExtensionControlsEmbed

from .base import AdminPage
from ...types import AdminSection
from ...selects import ExtensionSelect

if TYPE_CHECKING:
    from discord import Embed, ui
    from bot.icons import IconRegistry
    from ..views.admin import AdminView


__all__ = (
    "ExtensionControlsPage",
)


class ExtensionControlsPage(AdminPage):
    """
    The per-extension switches, and the reload beside them.

    Two selects over the same list rather than a button per extension: the
    list is discovered from config and could grow past what a row of
    buttons holds, and a select carries each switch's current state in its
    own option.

    Two selects rather than one, because the two do opposite things. A
    toggle refuses an extension's commands and leaves its code alone; a
    reload replaces the code and leaves the switch where it was. Putting
    both behind one select would mean an admin reaching for one and
    getting the other.
    """

    TOGGLE_ROW = 1
    RELOAD_ROW = 2

    def __init__(
        self,
        view:       AdminView,
        icons:      IconRegistry,
        extensions: dict[str, bool],
    ) -> None:
        super().__init__(view, icons, section=AdminSection.EXTENSIONS)
        self._extensions = extensions

    def build_embed(self) -> Embed:
        return ExtensionControlsEmbed(
            icons      = self._icons,
            extensions = self._extensions,
        )

    def build_controls(self) -> list[ui.Item]:
        return [
            ExtensionSelect(
                icons       = self._icons,
                rows        = list(self._extensions.items()),
                on_click    = self._view.toggle_extension,
                placeholder = "Toggle an extension...",
                row         = self.TOGGLE_ROW,
            ),
            ExtensionSelect(
                icons       = self._icons,
                rows        = list(self._extensions.items()),
                on_click    = self._view.reload_extension,
                placeholder = "Reload an extension...",
                row         = self.RELOAD_ROW,
            ),
        ]
