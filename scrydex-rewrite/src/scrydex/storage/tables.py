from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.account import Feature
from scrydex.lib import TCG

if TYPE_CHECKING:
    from collections.abc import Collection


__all__ = (
    "PRODUCT_GAMES",
    "FEATURE_COLUMNS",
    "features_filter",
    "table_prefix",
    "entity_tables",
)


PRODUCT_GAMES = frozenset({TCG.POKEMON, TCG.ONE_PIECE})
"""The games with a table of sealed products."""

FEATURE_COLUMNS = {
    Feature.RAW_PRICES:    "has_raw_prices",
    Feature.GRADED_PRICES: "has_graded_prices",
    Feature.POP_REPORTS:   "has_pop_reports",
}
"""The features a card or a collection can be held with, and the column
that says so."""


def features_filter(features: Collection[Feature]) -> str:
    """Return a ``WHERE`` fragment requiring each feature's column."""
    return "".join(
        f" AND {column} = 1"
        for feature, column in FEATURE_COLUMNS.items()
        if feature in features
    )


def table_prefix(tcg: TCG) -> str:
    """Return what every table of one game is named with."""
    return f"scrydex_{tcg.package}"


def entity_tables(tcg: TCG | None = None) -> list[str]:
    """Return the entity tables of one game, or of every game."""
    tables = []
    for game in TCG if tcg is None else (tcg,):
        kinds = ["cards", "expansions", "pop_reports", "prices"]
        if game in PRODUCT_GAMES:
            kinds.append("products")
        if game is TCG.POKEMON:
            kinds.append("listings")
        tables += [f"{table_prefix(game)}_{kind}" for kind in kinds]
    return sorted(tables)
