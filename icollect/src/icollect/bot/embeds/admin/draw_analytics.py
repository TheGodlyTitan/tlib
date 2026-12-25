from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from api.analytics import DrawStats


__all__ = (
    "DrawAnalyticsEmbed",
)


class DrawAnalyticsEmbed(Embed):
    """
    What players draw, and how much of it the pity pool handed them.

    Every figure below the all-time totals is windowed, which is the only
    way the distribution says anything about the rarity tables as they are
    now. An all-time split is diluted by every draw ever made, including
    the ones made against tables that have since been re-authored.

    Prints rather than cards
    -----------------------
    The most-drawn list is keyed on prints, because a card with three
    variants is three prints and which variant players actually pull is
    what a rarity table is tuned against. The expansion and series lists
    are the same counts folded up through the catalog graph, so all three
    reconcile against each other.
    """

    def __init__(
        self,
        icons: IconRegistry,
        stats: DrawStats,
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
        stats = self._stats
        lines = [
            f"> - **All time:** `{stats.total:,}`",
            f"> - **Drawers:** `{stats.drawers:,}`",
        ]

        if stats.window:
            lines += [
                f"> - **Last `{stats.window:,}`:** `{stats.recent:,}`",
                f"> - **Active drawers:** `{stats.recent_drawers:,}`",
                f"> - **Pity rate:** `{stats.pity_rate:.1f}%`  ·  "
                f"`{stats.pity_draws:,}` draws",
            ]
        else:
            lines.append("> -# *No draws logged yet.*")

        return (
            "**```Draw Analytics```**\n"
            + "\n".join(lines)
            + "\n\n"
        )

    def _build_fields(self) -> None:
        self._add_pools()
        self._add_rarities()
        self._add_top("Most Drawn Prints", "cards", self._stats.top_prints)
        self._add_top(
            "Most Drawn Expansions", "archive", self._stats.top_expansions,
        )
        self._add_top("Most Drawn Series", "series", self._stats.top_series)

    def _add_pools(self) -> None:
        per_pool = self._stats.draws_per_pool
        if not per_pool:
            return

        self.add_field(
            name   = f"{self._icons.get_ui('package_open')}   Draws Per Pool",
            value  = ">>> " + "\n".join(
                f"- **{pool_id}:** `{count:,}`"
                for pool_id, count in per_pool.items()
            ),
            inline = True,
        )

    def _add_rarities(self) -> None:
        rarities = self._stats.top_rarities
        if not rarities:
            return

        total = sum(rarities.values()) or 1
        lines = [
            f"- {self._icons.get_rarity(rarity)}  **{rarity.label}:** "
            f"`{count:,}` ({count / total * 100:.1f}%)"
            for rarity, count in list(rarities.items())[:8]
        ]

        self.add_field(
            name   = f"{self._icons.get_ui('star_yellow')}   Rarity Split",
            value  = ">>> " + "\n".join(lines),
            inline = True,
        )

    def _add_top(
        self,
        heading: str,
        icon:    str,
        ranked:  list[tuple[str, int]],
    ) -> None:
        """Render one ranked list, or nothing when the window is empty."""
        if not ranked:
            return

        self.add_field(
            name   = f"{self._icons.get_ui(icon)}   {heading}",
            value  = ">>> " + "\n".join(
                f"- **{name}:** `{draws:,}`" for name, draws in ranked
            ),
            inline = False,
        )
