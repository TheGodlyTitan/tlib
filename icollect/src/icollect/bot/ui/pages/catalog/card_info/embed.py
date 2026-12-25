from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    Embed,
    Color,
    utils,
)

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from api.content import Card


__all__ = (
    "CardInfoEmbed",
)


class CardInfoEmbed(Embed):
    """
    Everything known about one card: identity, classification, prints.

    Every ancestor is reached by walking the card (`card.set`,
    `card.expansion`) rather than by reading a denormalised name off the
    card itself. That is the whole point of the catalog graph, and it is
    why the subset line below can compare the set and expansion names
    without a lookup.
    """

    def __init__(
        self,
        icons: IconRegistry,
        card:  Card,
    ) -> None:
        self._icons = icons
        self._card  = card

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        artwork = card.primary_print.artwork_url if card.primary_print else card.image_url
        if artwork:
            self.set_image(url=artwork)

        self.set_footer(
            text = f"{card.id} • Art by {card.artist}" if card.artist else card.id
        )

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        card  = self._card
        icons = self._icons

        card_icon = icons.get_card(card.supertype, card.energy, card.subtypes)

        lines = [
            "**```Card Info```**",
            f"> - {card_icon}  **Card: `{card.name}`** *`#{card.number}`*",
            f"> - {icons.get_rarity(card.rarity)}  **Rarity: `{card.rarity.label}`**",
            f"> - {icons.get_expansion(card.expansion_id)}  "
            f"**Expansion: `{self._origin()}`**",
        ]

        if card.pokedex:
            numbers = " · ".join(f"`#{number}`" for number in card.pokedex)
            lines.append(f"> - {icons.get_ui('pokedex')}  **Pokédex: {numbers}**")

        subtypes = " · ".join(card.subtype_labels) or "None"
        lines.append(f"> - {card_icon}  **Subtypes: `{subtypes}`**")

        if card.is_multi_energy:
            energies = " · ".join(
                f"{icons.get_energy(energy)} `{energy.label}`"
                for energy in card.energies
            )
            lines.append(f"> - {card_icon}  **Types: {energies}**")

        lines.extend(self._print_lines())

        return "\n".join(lines) + "\n"

    def _origin(self) -> str:
        """
        Name where the card comes from, naming the set only when it differs.

        A single-set expansion shares its name with its set, so printing
        both would read "Jungle - Jungle".
        """
        card = self._card
        if card.set.name == card.expansion.name:
            return card.expansion.name
        return f"{card.expansion.name} - {card.set.name}"

    def _print_lines(self) -> list[str]:
        """Render the card's variant prints, if it has any."""
        variants = self._card.variant_prints
        if not variants:
            return []

        lines = [f"> - {self._icons.get_ui('cards')}  **Variants:**"]
        lines += [f">   - `{print_.variant}`" for print_ in variants]
        return lines
