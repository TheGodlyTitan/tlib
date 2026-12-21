from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

if TYPE_CHECKING:
    from typing import Sequence
    from bot.icons import IconRegistry
    from api.analytics import SimulationResult


__all__ = (
    "SimulatorEmbed",
)


class SimulatorEmbed(Embed):
    """
    A dry run against the real pools, or the prompt to start one.

    States plainly that nothing is written, because the whole value of
    this panel depends on trusting that: a distribution check that might
    have issued cards is one nobody will run on production.
    """

    def __init__(
        self,
        icons:    IconRegistry,
        pool_ids: Sequence[str],
        result:   SimulationResult | None = None,
    ) -> None:
        self._icons    = icons
        self._pool_ids = pool_ids
        self._result   = result

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        if result is not None:
            self._build_fields(result)

    def _build_description(self) -> str:
        if self._result is None:
            pools = (
                "  ·  ".join(f"`{p}`" for p in self._pool_ids)
                or "-# *none configured*"
            )
            return (
                "**```Draw Simulator```**\n"
                "> -# *Rolls a real pool and reports the distribution. "
                "Writes nothing — no copies, no history, no pity, no "
                "cooldown.*\n"
                f"> - **Pools:** {pools}\n"
                "\n"
            )

        result   = self._result
        coverage = (
            0.0 if not result.pool_prints
            else result.unique_prints / result.pool_prints * 100
        )
        return (
            "**```Draw Simulator```**\n"
            f"> - **Pool:** `{result.pool_id}`\n"
            f"> - **Rolls:** `{result.rolls:,}`  in `{result.elapsed_ms:.0f}ms`\n"
            f"> - **Prints seen:** `{result.unique_prints:,}` of "
            f"`{result.pool_prints:,}`  -# ({coverage:.1f}% of the pool)\n"
            "\n"
        )

    def _build_fields(self, result: SimulationResult) -> None:
        if result.rarities:
            self.add_field(
                name   = f"{self._icons.get_ui('star_yellow')}   Distribution",
                value  = ">>> " + "\n".join(
                    f"- {self._icons.get_rarity(rarity)}  "
                    f"**{rarity.label}:** `{count:,}`  "
                    f"-# ({result.share(rarity):.2f}%)"
                    for rarity, count in result.rarities.items()
                ),
                inline = False,
            )

        if result.top_cards:
            self.add_field(
                name   = f"{self._icons.get_ui('cards')}   Most Rolled",
                value  = ">>> " + "\n".join(
                    f"- **{name}** — `{hits:,}`"
                    for name, hits in result.top_cards
                ),
                inline = False,
            )
