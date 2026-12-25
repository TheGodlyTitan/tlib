from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from api.analytics import EconomyStats


__all__ = (
    "EconomyAnalyticsEmbed",
)


class EconomyAnalyticsEmbed(Embed):
    """
    Everything players hold, per currency.

    Lists every currency including the ones nobody holds, unlike the
    player inspector's balances. A zero here is the figure: a currency the
    game mints and nobody has is a currency nothing is paying out.
    """

    def __init__(
        self,
        icons: IconRegistry,
        stats: EconomyStats,
    ) -> None:
        self._icons = icons
        self._stats = stats

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self._build_fields()

    def _build_description(self) -> str:
        return (
            "**```Economy Analytics```**\n"
            "> -# *Totals across every player, active and soft-deleted. A "
            "purge removes the balances with the account.*\n"
            "\n"
        )

    def _build_fields(self) -> None:
        circulation = self._stats.circulation

        self.add_field(
            name   = f"{self._icons.get_ui('landmark')}   In Circulation",
            value  = ">>> " + "\n".join(
                f"- {self._icons.get_currency(currency)}  "
                f"**{currency.label}:** `{amount:,}`"
                for currency, amount in circulation.items()
            ),
            inline = False,
        )
