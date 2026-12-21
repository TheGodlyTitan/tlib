from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from api.moderation import ActionResult


__all__ = (
    "ActionResultEmbed",
)


class ActionResultEmbed(Embed):
    """
    What one action did, and who it was done to.

    Orange rather than red for an action that took no effect: unbanning an
    ID that was never banned is a correct outcome, not an error, and
    colouring it like a failure would train an admin to retry it.

    `target` is optional because not every action has one. An extension
    toggle and a rejected modal entry both report through here, and naming
    a player on either would state something untrue about who was
    affected.
    """

    def __init__(
        self,
        icons:  IconRegistry,
        result: ActionResult,
        target: int | None = None,
    ) -> None:
        self._icons  = icons
        self._result = result
        self._target = target

        super().__init__(
            description = self._build_description(),
            color       = Color.green() if result.ok else Color.orange(),
            timestamp   = utils.utcnow(),
        )

    def _build_description(self) -> str:
        result = self._result
        mark   = self._icons.get_ui("check_green" if result.ok else "info")

        lines = [
            "**```Action```**",
            f"> {mark}  {result.summary}",
        ]

        if self._target is not None:
            lines.append(
                f"> - **Player:** <@{self._target}>  `{self._target}`"
            )
        if result.detail:
            lines.append(f"> -# {result.detail}")

        return "\n".join(lines)
