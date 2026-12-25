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
        Expansion,
        Card,
    )
    from .options import CardCatalogOptions


__all__ = (
    "CardCatalogEmbed",
)


class CardCatalogEmbed(Embed):
    """
    One page of cards within an expansion, as a table.

    Each row is type icon, rarity icon, collector number and name. A card's
    set is read off the card itself rather than looked up by ID; `card.set`
    is a reference the catalog already holds, so the row needs no lookup at
    all to print a number against its set total.
    """

    NAME_WIDTH = 25

    def __init__(
        self,
        icons:     IconRegistry,
        expansion: Expansion,
        card_list: Sequence[Card],
        options:   CardCatalogOptions,
    ) -> None:
        self._icons     = icons
        self._expansion = expansion
        self._card_list = card_list
        self._options   = options

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        expansion_icon = self._icons.get_expansion(self._expansion.id)
        order_icon     = self._icons.get_ui(self._options.order.icon)
        filter_icon    = self._icons.get_ui("funnel")
        return (
            "**```Card Catalog```**\n"
            f"> - {expansion_icon}  **Expansion:** `{self._expansion.name}`\n"
            f"> - {order_icon}  **Order By:** `{self._options.order.value}`\n"
            f"> - {filter_icon}  **Filters:** {self._build_filters()}\n"
            "\n"
            f"{self._build_table()}"
        )

    def _build_filters(self) -> str:
        filters = self._options.filters
        if filters.is_empty:
            return "`None`"

        lines: list[str] = []

        def add(text: str) -> None:
            lines.append(f">   - {text}")

        if filters.secrets_only:
            add("`Secrets only`")
        if filters.supertypes:
            add(self._join("Supertype", (s.label for s in filters.supertypes)))
        if filters.rarities:
            add(self._join("Rarity", (r.label for r in filters.rarities)))
        if filters.energy:
            add(self._join("Energy", (e.label for e in filters.energy)))
        if filters.subtypes:
            add(self._join("Subtype", filters.subtypes.labels))
        if filters.set_ids:
            names = [
                set_.name
                for set_ in self._expansion.sets
                if set_.id in filters.set_ids
            ]
            if names:
                add(self._join("Set", names))

        return "\n" + "\n".join(lines)

    @staticmethod
    def _join(label: str, values) -> str:
        """Render one filter line: a label and its values, each in a span."""
        return f"{label}: " + ", ".join(f"`{value}`" for value in values)

    # ── Table ─────────────────────────────────────────────────────────────────

    def _build_table(self) -> str:
        if not self._card_list:
            return "> -# *No cards found.*\n"
        return "\n".join(self._build_row(card) for card in self._card_list)

    def _build_row(self, card: Card) -> str:
        name = f"{card.name:<{self.NAME_WIDTH}}"
        return (
            f"{self._icons.get_card(card.supertype, card.energy, card.subtypes)} "
            f"{self._icons.get_rarity(card.rarity)} "
            f"{self._format_number(card.number, card.set.printed_total)} "
            f"**`{name}`**"
        )

    @staticmethod
    def _format_number(number: str, printed_total: str) -> str:
        """
        Render a collector number against its set total, right-aligned.

        Promo and subset numbers are not always numeric — "SWSH284", "TG12",
        "H5" — so a non-numeric number is padded as text rather than passed
        to `int`, which is what made the v1 version raise on those sets.
        """
        total = str(printed_total)
        if number.isdigit():
            return f"`[{int(number):>3}/{total:<3}]`"
        return f"`[{number:>{len(total)}}/{total}]`"
