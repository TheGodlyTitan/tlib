from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils


if TYPE_CHECKING:
    from bot.icons import IconRegistry


__all__ = (
    "ExtensionControlsEmbed",
)


class ExtensionControlsEmbed(Embed):
    """
    The per-extension switches, and what flipping one actually does.

    States the two properties of this control that are easy to assume
    wrongly: the extension stays loaded (so no command re-sync is
    needed), and the change is in memory only (so a restart reverts it).
    Both matter to whoever is deciding whether to use this during an
    incident.

    The switch icon leads the row rather than following the name, so a
    column of six extensions can be read down for the one that is off
    without reading any of their names.
    """

    def __init__(
        self,
        icons:      IconRegistry,
        extensions: dict[str, bool],
    ) -> None:
        self._icons      = icons
        self._extensions = extensions

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self._build_fields()

    def _build_description(self) -> str:
        return (
            "**```Extension Controls```**\n"
            "> -# *Disabling an extension refuses its commands. The "
            "extension stays loaded and its commands stay registered, so "
            "nothing needs re-syncing and the switch takes effect on the "
            "next invocation.*\n"
            "> -# *Reloading re-imports its code. A failed reload rolls "
            "back to the version that was serving.*\n"
            "> -# *A toggle is in memory only. A restart returns to "
            "`config/game/*.yml`.*\n"
            "\n"
        )

    def _build_fields(self) -> None:
        if not self._extensions:
            self.add_field(
                name  = "​",
                value = "> -# *No extension exposes an enabled switch.*",
            )
            return

        self.add_field(
            name   = "​",
            value  = ">>> " + "\n".join(
                f"- {self._icons.get_toggle(enabled)}  **{name.title()}**"
                for name, enabled in self._extensions.items()
            ),
            inline = False,
        )
