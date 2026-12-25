from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    CheckboxGroupOption,
    RadioGroupOption,
    SelectOption,
    Interaction,
    ui,
)

from lib.enums import ExpansionType

from .options import ExpansionCatalogOptions
from .filter  import ExpansionCatalogFilter
from .order   import ExpansionCatalogOrder

if TYPE_CHECKING:
    from typing import Sequence
    from bot.icons import IconRegistry
    from api.content import Expansion
    from ....types import ItemCallback


__all__ = (
    "OptionsModal",
)

SUBSETS_ONLY = "subsets_only"


class OptionsModal(ui.Modal, title="Expansion Catalog Options"):
    """
    Filter and sort options for the expansion catalog.

    The type select offers only the types present in the rows on screen.
    """

    contents = ui.Label(
        text      = "Contents",
        component = ui.CheckboxGroup(
            custom_id = "contents_select",
            required  = False,
            options   = [
                CheckboxGroupOption(
                    label       = "Subsets only",
                    value       = SUBSETS_ONLY,
                    description = "Only expansions split into more than one set",
                ),
            ],
        ),
    )

    type_filter = ui.Label(
        text      = "Expansion Type",
        component = ui.Select(
            custom_id   = "type_select",
            placeholder = "Filter by type...",
            min_values  = 0,
            max_values  = 1,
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
                for order in ExpansionCatalogOrder
            ],
        ),
    )

    def __init__(
        self,
        icons:           IconRegistry,
        expansion_list:  Sequence[Expansion],
        current_options: ExpansionCatalogOptions,
        on_submit:       ItemCallback[ExpansionCatalogOptions | None],
    ) -> None:
        super().__init__()

        self._icons          = icons
        self._expansion_list = expansion_list
        self._options        = current_options
        self._on_submit      = on_submit

        self._setup_contents()
        self._setup_type_filter()
        self._setup_order()

    # ── Setup ─────────────────────────────────────────────────────────────────

    def _setup_contents(self) -> None:
        for option in self.contents.component.options:
            if option.value == SUBSETS_ONLY:
                option.default = self._options.filters.subsets is True

    def _setup_type_filter(self) -> None:
        types  = sorted(
            {expansion.type for expansion in self._expansion_list},
            key=lambda t: t.name,
        )
        active = self._options.filters.expansion_type

        options = [
            SelectOption(
                label   = expansion_type.label,
                value   = expansion_type.name,
                emoji   = self._icons.get_expansion_type(expansion_type),
                default = expansion_type is active,
            )
            for expansion_type in types
        ]

        if not options:
            self.remove_item(self.type_filter)
            return

        self.type_filter.component.options = options

    def _setup_order(self) -> None:
        current = self._options.order.value
        for option in self.order.component.options:
            option.default = option.value == current

    # ── Submit ────────────────────────────────────────────────────────────────

    async def on_submit(self, interaction: Interaction) -> None:
        values = self.type_filter.component.values
        chosen = self.contents.component.values

        await self._on_submit(
            interaction,
            ExpansionCatalogOptions(
                filters = ExpansionCatalogFilter(
                    expansion_type = ExpansionType[values[0]] if values else None,
                    # An unticked box means "do not filter", not "only
                    # expansions without subsets" — so None, never False.
                    subsets        = True if SUBSETS_ONLY in chosen else None,
                ),
                order = ExpansionCatalogOrder(self.order.component.value),
            ),
        )
