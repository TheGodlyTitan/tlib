from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    Embed,
    Color,
    utils,
)

if TYPE_CHECKING:
    from typing import Sequence
    from bot.icons import IconRegistry
    from api.content import (
        CardQuery,
        Card,
    )


__all__ = (
    "CardFinderEmbed",
)


class CardFinderEmbed(Embed):
    """
    One page of search results, as a table.

    Renders catalog cards, the same objects every other catalog embed
    renders. A find filters the snapshot and slices one page out of the
    answer, so every row is already resolved before this sees it and
    nothing here touches the database.
    """

    def __init__(
        self,
        icons:     IconRegistry,
        query:     CardQuery,
        card_list: Sequence[Card],
        total:     int,
    ) -> None:
        self._icons     = icons
        self._query     = query
        self._card_list = card_list
        self._total     = total

        # Dynamic widths based on current page content
        self._name_width = max((len(card.name) for card in card_list), default=24)
        self._set_width  = max((len(card.set.name) for card in card_list), default=18)

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        cards_icon  = self._icons.get_ui("playing_cards")
        filter_icon = self._icons.get_ui("funnel")
        return (
            "**```Card Finder```**\n"
            f"> - {cards_icon}  **Matches:** `{self._total}`\n"
            f"> - {filter_icon}  **Filters:** {self._build_filters()}\n"
            "\n"
            f"{self._build_table()}"
        )

    def _build_filters(self) -> str:
        from api.content.live import live_catalog

        catalog = live_catalog()
        lines: list[str] = []

        if self._query.name is not None:
            lines.append(f"Name: `{self._query.name}`")
        if self._query.artist is not None:
            lines.append(f"Artist: `{self._query.artist}`")
        if self._query.rarity is not None:
            lines.append(f"Rarity: `{self._query.rarity.label}`")
        if self._query.supertype is not None:
            lines.append(f"Supertype: `{self._query.supertype.label}`")
        if self._query.energy is not None:
            labels = ", ".join(f"`{energy.label}`" for energy in self._query.energy)
            lines.append(f"Energy: {labels}")
        if self._query.subtypes is not None:
            labels = ", ".join(f"`{label}`" for label in self._query.subtypes.labels)
            lines.append(f"Subtype: {labels}")
        if self._query.pokedex is not None:
            lines.append(f"Pokédex: `#{self._query.pokedex}`")
        if self._query.secret is not None:
            lines.append("Secrets: `Only`" if self._query.secret else "Secrets: `Excluded`")
        if self._query.series_id is not None:
            name = next((c.series.name for c in self._card_list if c.series.id == self._query.series_id), None)
            if name is None and catalog is not None:
                series = catalog.series_by_id(self._query.series_id)
                if series is not None:
                    name = series.name
            lines.append(f"Series: `{name or self._query.series_id}`")
        if self._query.expansion_id is not None:
            name = next((c.expansion.name for c in self._card_list if c.expansion.id == self._query.expansion_id), None)
            if name is None and catalog is not None:
                expansion = catalog.expansion(self._query.expansion_id)
                if expansion is not None:
                    name = expansion.name
            lines.append(f"Expansion: `{name or self._query.expansion_id}`")
        if self._query.set_id is not None:
            name = next((c.set.name for c in self._card_list if c.set.id == self._query.set_id), None)
            if name is None and catalog is not None:
                set_ = catalog.set(self._query.set_id)
                if set_ is not None:
                    name = set_.name
            lines.append(f"Set: `{name or self._query.set_id}`")

        if not lines:
            return "`None`"
        return "\n" + "\n".join(f">   - {line}" for line in lines)

    # ── Table ─────────────────────────────────────────────────────────────────

    def _build_table(self) -> str:
        if not self._card_list:
            return (
                "> -# *Nothing matched. Try fewer filters, or check the*\n"
                "> -# *spelling of a name or artist.*\n"
            )
        return "\n".join(self._build_row(card) for card in self._card_list)

    def _build_row(self, card: Card) -> str:
        name = f"{card.name:<{self._name_width}}"
        set_ = f"{card.set.name:<{self._set_width}}"
        return (
            f"{self._icons.get_card(card.supertype, card.energy, card.subtypes)} "
            f"{self._icons.get_rarity(card.rarity)} "
            f"`[{card.number:>4}]` "
            f"**`{name}`** "
            f"*`{set_}`*"
        )
