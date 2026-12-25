from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

if TYPE_CHECKING:
    from typing import Sequence
    from bot.icons import IconRegistry
    from bot.ui import LabelledOption


__all__ = (
    "GameAnalyticsEmbed",
)


class GameAnalyticsEmbed(Embed):
    """
    The hub the six analytics scopes hang off.

    Carries no figures of its own, which is the point. The single panel it
    replaced ran every aggregate for every render, so an admin reading the
    circulation waited on the draw tallies and the per-table row counts.
    A hub that only lists the scopes costs nothing to open.

    Takes the scopes rather than importing the enum, so this module
    stays clear of the admin cog. The page that opens the hub owns
    that vocabulary and hands it over.
    """

    def __init__(
        self,
        icons:  IconRegistry,
        scopes: Sequence[LabelledOption],
    ) -> None:
        self._icons  = icons
        self._scopes = scopes

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self._build_fields()

    def _build_description(self) -> str:
        return (
            "**```Game Analytics```**\n"
            "> -# *Each scope queries only what it shows, so pick the one "
            "you came for.*\n"
            "\n"
        )

    def _build_fields(self) -> None:
        self.add_field(
            name   = "​",
            value  = "**```Scopes```**\n" + "\n".join(
                f"> - {self._icons.get_ui(scope.icon)}  "
                f"**{scope.label}**\n"
                f"> -# {scope.summary}"
                for scope in self._scopes
            ),
            inline = False,
        )
