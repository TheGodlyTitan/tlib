from __future__ import annotations
from typing import TYPE_CHECKING
from collections import Counter

from discord import (
    Embed,
    Color,
    utils,
)

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from api.content import Expansion


__all__ = (
    "ExpansionSummaryEmbed",
)


class ExpansionSummaryEmbed(Embed):
    """
    An expansion in full: metadata, card and print totals, rarity counts.

    Every number here is read from the expansion's build-time stats
    (`card_stats`, `print_stats`) or computed in one pass over its cards.
    The v1 version instead called a dozen accessors that no longer exist
    (`unique_rarities`, `rarity_weights`, `rarity_counts`, `pull_rate`,
    `display_name`, `series_name`), which is why this page never rendered.

    Pull chances are deliberately absent: a player should not be able to
    read the exact odds off the page. Counts are actual cards at that
    rarity across every set in the expansion.

    Pocket rarities render as icons only. Their labels are sequences of
    diamonds and stars, which are already the icon.
    """

    def __init__(
        self,
        icons:     IconRegistry,
        expansion: Expansion,
    ) -> None:
        self._icons     = icons
        self._expansion = expansion

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        if expansion.symbol_url:
            self.set_thumbnail(url=expansion.symbol_url)
        if expansion.logo_url:
            self.set_image(url=expansion.logo_url)

        self._build_fields()

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        return (
            self._build_info_section()
            + self._build_subset_section()
            + self._build_rarity_section()
            + "**```Cards & Prints```**\n"
        )

    def _build_info_section(self) -> str:
        expansion = self._expansion
        icons     = self._icons
        released  = expansion.release_date.strftime("%d %b %Y")

        return (
            "**```Expansion Summary```**\n"
            f"> - {icons.get_expansion(expansion.id)}  "
            f"**Name: `{expansion.name}` *`({expansion.code})`***\n"
            f"> - {icons.get_mascot(expansion.series.id)}  "
            f"**Series: `{expansion.series.name}`**\n"
            f"> - {icons.get_expansion_type(expansion.type)}  "
            f"**Type: `{expansion.type.label}`**\n"
            f"> - {icons.get_ui('clock')}  **Released: `{released}`**\n"
        )

    def _build_subset_section(self) -> str:
        """List the expansion's subsets, if it has any."""
        expansion = self._expansion
        if not expansion.has_subsets:
            return ""
        lines = [
            f"> - {self._icons.get_ui('playing_cards_fan')}  **Subsets:**"
        ]
        lines += [
            f">   - **`{subset.name}`** *`{subset.card_count} cards`*"
            for subset in expansion.subsets
        ]
        return "\n".join(lines) + "\n"

    def _build_rarity_section(self) -> str:
        """
        List every rarity in the expansion with its card count.

        Labels are padded inside a code span so the counts line up, which
        Discord's proportional text will not do on its own. Rarities are
        ordered by how many cards carry them, commonest first.
        """
        counts = Counter(
            card.rarity for card in self._expansion.cards
        ).most_common()
        if not counts:
            return ""

        lines = ["**```Rarities```**"]

        if self._expansion.category_type.is_pocket:
            lines += [
                f"> - {self._icons.get_rarity(rarity)} "
                f"`{'x' + str(count):>5}`"
                for rarity, count in counts
            ]
        else:
            width = max(len(rarity.label) for rarity, _ in counts)
            lines += [
                f"> - {self._icons.get_rarity(rarity)} "
                f"**`{rarity.label:<{width}}`** `{'x' + str(count):>5}`"
                for rarity, count in counts
            ]

        return "\n".join(lines) + "\n"

    # ── Fields ────────────────────────────────────────────────────────────────

    def _build_fields(self) -> None:
        """
        Add the card and print totals as two inline fields.

        Side by side under the one description header: cards on the left,
        prints on the right.
        """
        icons = self._icons

        self.add_field(
            name   = f"{icons.get_ui('playing_card')}   Cards",
            value  = self._build_card_value(),
            inline = True,
        )
        self.add_field(
            name   = f"{icons.get_ui('playing_cards')}   Prints",
            value  = self._build_print_value(),
            inline = True,
        )

    def _build_card_value(self) -> str:
        stats   = self._expansion.card_stats
        icons   = self._icons

        lines = [f"- {icons.get_ui('playing_cards_fan')} **Total:** `{stats.total}`"]

        lines += [
            f"- {icons.get_ui('playing_card')} **Secrets:** `{stats.secret}`",
            f"- {icons.get_ui('star')} **Rare+:** `{stats.rare_plus}`",
        ]
        return ">>> " + "\n".join(lines)

    def _build_print_value(self) -> str:
        stats = self._expansion.print_stats
        icons = self._icons
        return ">>> " + "\n".join([
            f"- {icons.get_ui('playing_cards_fan')} **Total:** `{stats.total}`",
            f"- {icons.get_ui('playing_card')} **Variants:** `{stats.variant}`",
            f"- {icons.get_ui('star')} **Chase:** `{stats.chase}`",
        ])
