from __future__ import annotations
from typing import TYPE_CHECKING
from functools import reduce
from operator import or_

from discord import (
    CheckboxGroupOption,
    RadioGroupOption,
    SelectOption,
    Interaction,
    ui,
)

from lib.enums import (
    CardSupertype,
    CardEnergy,
    CardRarity,
)

from ....selects import MAX_SELECT_OPTIONS
from ....modals import (
    supertype_options,
    energy_options,
    rarity_options,
)
from .options import CardCatalogOptions
from .filter  import CardCatalogFilter
from .order   import CardCatalogOrder

if TYPE_CHECKING:
    from typing import Sequence
    from bot.icons import IconRegistry
    from api.content import (
        Expansion,
        Card,
    )
    from ....types import ItemCallback


__all__ = (
    "OptionsModal",
)

SECRETS_ONLY = "secrets_only"

# Discord caps a select at 25 options.



class OptionsModal(ui.Modal, title="Card Catalog Options"):
    """
    Filter and sort options for the card catalog.

    Every select is populated from the expansion and the cards actually on
    screen, so the modal can only ever offer a filter that matches
    something. Rarities are ordered by the set's own pull chances — most
    common first — which is the order a player thinks about a set in.

    Built fresh per open and holds no reference to the view; the chosen
    options leave by the submit callback.
    """

    contents = ui.Label(
        text      = "Cards & Sets",
        component = ui.CheckboxGroup(
            custom_id = "contents_select",
            required  = False,
            options   = [],
        ),
    )

    rarity_filter = ui.Label(
        text      = "Rarity",
        component = ui.Select(
            custom_id   = "rarity_select",
            placeholder = "Filter by rarity...",
            min_values  = 0,
            max_values  = MAX_SELECT_OPTIONS,
            required    = False,
            options     = [],
        ),
    )

    supertype_filter = ui.Label(
        text      = "Supertype",
        component = ui.Select(
            custom_id   = "supertype_select",
            placeholder = "Filter by supertype...",
            min_values  = 0,
            max_values  = 3,
            required    = False,
            options     = [],
        ),
    )

    energy_filter = ui.Label(
        text      = "Pokémon Type",
        component = ui.Select(
            custom_id   = "energy_select",
            placeholder = "Filter by type...",
            min_values  = 0,
            max_values  = MAX_SELECT_OPTIONS,
            required    = False,
            options     = [],
        ),
    )

    order = ui.Label(
        text      = "Order By",
        component = ui.RadioGroup(
            custom_id = "order_select",
            required  = True,
            options   = [
                RadioGroupOption(label=order.value, value=order.value)
                for order in CardCatalogOrder
            ],
        ),
    )

    def __init__(
        self,
        icons:           IconRegistry,
        expansion:       Expansion,
        card_list:       Sequence[Card],
        current_options: CardCatalogOptions,
        on_submit:       ItemCallback[CardCatalogOptions | None],
    ) -> None:
        super().__init__()

        self._icons     = icons
        self._expansion = expansion
        self._card_list = card_list
        self._options   = current_options
        self._on_submit = on_submit

        self._setup_contents()
        self._setup_rarity_filter()
        self._setup_supertype_filter()
        self._setup_energy_filter()
        self._setup_order()

    # ── Setup ─────────────────────────────────────────────────────────────────

    def _setup_contents(self) -> None:
        """
        Build the secrets toggle, plus one checkbox per set.

        Set checkboxes appear only for an expansion that has subsets —
        offering to filter a single-set expansion down to that one set is a
        control that cannot change anything.
        """
        filters = self._options.filters

        options = [
            CheckboxGroupOption(
                label       = "Secrets only",
                value       = SECRETS_ONLY,
                description = "Only cards numbered beyond the set total",
                default     = filters.secrets_only,
            ),
        ]

        if self._expansion.has_subsets:
            options += [
                CheckboxGroupOption(
                    label       = set_.name,
                    value       = set_.id,
                    description = f"{set_.card_count} cards",
                    default     = set_.id in filters.set_ids,
                )
                for set_ in self._expansion.sets
            ]

        self.contents.component.options = options[:MAX_SELECT_OPTIONS]

    def _setup_rarity_filter(self) -> None:
        """
        Offer the rarities the expansion's sets configure, commonest first.

        Ordered by chance, so the list reads the way a pull-rate table does.
        A rarity configured by more than one set keeps its highest chance,
        since that is the one a player is most likely to see.
        """
        chances: dict[CardRarity, float] = {}
        for set_ in self._expansion.sets:
            for rarity, chance in set_.rarities.items():
                chances[rarity] = max(chance, chances.get(rarity, 0.0))

        ordered = sorted(chances, key=chances.get, reverse=True)

        self._apply(
            self.rarity_filter,
            rarity_options(
                self._icons, ordered,
                active = self._options.filters.rarities,
            ),
        )

    def _setup_supertype_filter(self) -> None:
        present = {card.supertype for card in self._card_list}

        self._apply(
            self.supertype_filter,
            supertype_options(
                self._icons,
                active = self._options.filters.supertypes,
                among  = present,
            ),
        )

    def _setup_energy_filter(self) -> None:
        """
        Offer the energy types the cards on screen actually carry.

        Each card contributes its individual types rather than its
        combination, so a Fire/Water card puts both Fire and Water on the
        list and appears under either.
        """
        present = {
            energy
            for card in self._card_list
            for energy in card.energy
        }

        self._apply(
            self.energy_filter,
            energy_options(
                self._icons,
                active = self._options.filters.energy,
                among  = present,
            ),
        )

    def _setup_order(self) -> None:
        current = self._options.order.value
        for option in self.order.component.options:
            option.default = option.value == current

    def _apply(self, label: ui.Label, options: list[SelectOption]) -> None:
        """
        Fill a select with options, or drop it when there are none.

        Parameters
        ----------
        label : `ui.Label`
            The labelled select to populate.
        options : `list[SelectOption]`
            The options to offer. Empty removes the control entirely —
            Discord rejects a select with no options, and an empty filter
            is nothing for the user to act on anyway.
        """
        if not options:
            self.remove_item(label)
            return

        trimmed = options[:MAX_SELECT_OPTIONS]
        label.component.options    = trimmed
        label.component.max_values = len(trimmed)

    # ── Submit ────────────────────────────────────────────────────────────────

    async def on_submit(self, interaction: Interaction) -> None:
        chosen       = self.contents.component.values
        secrets_only = SECRETS_ONLY in chosen
        set_ids      = frozenset(v for v in chosen if v != SECRETS_ONLY)

        await self._on_submit(
            interaction,
            CardCatalogOptions(
                filters = CardCatalogFilter(
                    secrets_only = secrets_only,
                    set_ids      = set_ids,
                    supertypes   = frozenset(
                        CardSupertype[value]
                        for value in self.supertype_filter.component.values
                    ),
                    rarities     = frozenset(
                        CardRarity(value)
                        for value in self.rarity_filter.component.values
                    ),
                    # Energy is stored on the card as one bitmask, so the
                    # selected types are folded into one here rather than
                    # kept as a set the filter would have to decompose.
                    energy       = reduce(
                        or_,
                        (
                            CardEnergy[value]
                            for value in self.energy_filter.component.values
                        ),
                        CardEnergy.NONE,
                    ),
                ),
                order = CardCatalogOrder(self.order.component.value),
            ),
        )
