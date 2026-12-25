from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    RadioGroupOption,
    SelectOption,
    Interaction,
    ui,
)

from lib.enums import SeriesEra

from .options import SeriesCatalogOptions
from .filter  import SeriesCatalogFilter
from .order   import SeriesCatalogOrder

if TYPE_CHECKING:
    from typing import Sequence
    from bot.icons import IconRegistry
    from api.content import Series
    from ....types import ItemCallback


__all__ = (
    "OptionsModal",
)


class OptionsModal(ui.Modal, title="Series Catalog Options"):
    """
    Filter and sort options for the series catalog.

    Built fresh each time it opens, from the rows currently on screen and
    the options currently applied. It never reaches into the view: what it
    can offer and what is already selected both arrive as arguments, and
    the result leaves by the submit callback.

    The era select offers only eras actually present in the rows, so the
    modal cannot offer a filter that would empty the page.
    """

    era_filter = ui.Label(
        text      = "Era",
        component = ui.Select(
            custom_id   = "era_select",
            placeholder = "Filter by era...",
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
                for order in SeriesCatalogOrder
            ],
        ),
    )

    def __init__(
        self,
        icons:           IconRegistry,
        series_list:     Sequence[Series],
        current_options: SeriesCatalogOptions,
        on_submit:       ItemCallback[SeriesCatalogOptions | None],
    ) -> None:
        super().__init__()

        self._icons       = icons
        self._series_list = series_list
        self._options     = current_options
        self._on_submit   = on_submit

        self._setup_era_filter()
        self._setup_order()

    # ── Setup ─────────────────────────────────────────────────────────────────

    def _setup_era_filter(self) -> None:
        eras   = sorted({series.era for series in self._series_list})
        active = self._options.filters.era

        options = [
            SelectOption(
                label   = era.full_label,
                value   = era.name,
                emoji   = self._icons.get_era(era),
                default = era is active,
            )
            for era in eras
        ]

        if not options:
            # Nothing to filter by. Offering an empty select is worse than
            # offering no select.
            self.remove_item(self.era_filter)
            return

        self.era_filter.component.options = options

    def _setup_order(self) -> None:
        current = self._options.order.value
        for option in self.order.component.options:
            option.default = option.value == current

    # ── Submit ────────────────────────────────────────────────────────────────

    async def on_submit(self, interaction: Interaction) -> None:
        values = self.era_filter.component.values
        era    = SeriesEra[values[0]] if values else None

        await self._on_submit(
            interaction,
            SeriesCatalogOptions(
                filters = SeriesCatalogFilter(era=era),
                order   = SeriesCatalogOrder(self.order.component.value),
            ),
        )
