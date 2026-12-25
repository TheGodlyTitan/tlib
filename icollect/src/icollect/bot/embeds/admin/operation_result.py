from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from bot.admin import OperationResult


__all__ = (
    "OperationResultEmbed",
)


class OperationResultEmbed(Embed):
    """
    What one operational task did, rendered from its own result lines.

    The service formats its own lines because only it knows what its
    outcome means — a sync report is per-scope tallies, a pool rebuild is
    per-pool counts, and flattening both into one shape here would lose
    the detail that makes either worth reading.
    """

    def __init__(
        self,
        icons:  IconRegistry,
        result: OperationResult,
    ) -> None:
        self._icons  = icons
        self._result = result

        super().__init__(
            description = self._build_description(),
            color       = Color.green() if result.ok else Color.red(),
            timestamp   = utils.utcnow(),
        )

    def _build_description(self) -> str:
        result = self._result
        mark   = self._icons.get_ui(
            "check_green" if result.ok else "x_red"
        )
        lines = "\n".join(f"> - {line}" for line in result.lines)

        return (
            f"**```{result.title}```**\n"
            f"> {mark}  **{'Done' if result.ok else 'Failed'}**  "
            f"-# in {result.elapsed_ms:.0f}ms\n"
            f"{lines}\n"
        )
