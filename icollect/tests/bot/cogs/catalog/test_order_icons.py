"""
`OptionsOrder.icon` against every order a catalog page offers.

Two gaps this closes: an order member added without an icon, which
would raise mid-embed, and an icon key that does not exist in
`config/icons/ui.yml`, which would silently render the fallback emoji.
"""
from __future__ import annotations
from pathlib import Path
import yaml

import pytest

from bot.ui.pages.catalog.card_catalog.order import (
    CardCatalogOrder,
)
from bot.ui.pages.catalog.expansion_catalog.order import (
    ExpansionCatalogOrder,
)
from bot.ui.pages.catalog.series_catalog.order import (
    SeriesCatalogOrder,
)

UI_YML   = Path(__file__).parents[4] / "config" / "icons" / "ui.yml"
UI_ICONS = yaml.safe_load(UI_YML.read_text(encoding="utf-8"))

ORDERS = [
    order
    for order_cls in (
        CardCatalogOrder,
        ExpansionCatalogOrder,
        SeriesCatalogOrder,
    )
    for order in order_cls
]


@pytest.mark.parametrize(
    "order",
    ORDERS,
    ids = lambda order: f"{type(order).__name__}.{order.name}",
)
def test_every_order_has_an_icon_defined_in_ui_yml(order) -> None:
    assert order.icon in UI_ICONS
