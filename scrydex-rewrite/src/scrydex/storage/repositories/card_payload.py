"""Taking a card's reports and prices out of its payload, and back."""
from __future__ import annotations
from typing import TYPE_CHECKING, Any
import json

from scrydex.account import Feature

if TYPE_CHECKING:
    from collections.abc import Mapping


__all__ = (
    "served_features",
    "split_card",
    "join_card",
)


def served_features(payload: dict[str, Any]) -> frozenset[Feature]:
    """Return the features a card payload carries.

    An empty report list counts: the API served reports, and nobody has
    graded the card. An absent one does not. The models cannot tell the two
    apart.
    """
    variants = payload.get("variants") or ()
    kinds    = {
        price.get("type")
        for variant in variants
        for price in variant.get("prices") or ()
    }
    features = set()
    if any(variant.get("pop_reports") is not None for variant in variants):
        features.add(Feature.POP_REPORTS)
    if "raw" in kinds:
        features.add(Feature.RAW_PRICES)
    if "graded" in kinds:
        features.add(Feature.GRADED_PRICES)
    return frozenset(features)


def split_card(
    payload: dict[str, Any],
) -> tuple[
    dict[str, Any],
    dict[str, list[Any]],
    dict[tuple[str, str], list[Any]],
]:
    """Return a card without its reports and prices, and both of those.

    Reports are keyed by variant, and prices by variant and kind. The card
    keeps both lists, empty, because its model requires them.
    """
    variants = payload.get("variants")
    names    = [variant["name"] for variant in variants or ()]
    if not names or len(set(names)) < len(names):
        # Nothing to take out, or two variants a key could not tell apart.
        return payload, {}, {}

    reports: dict[str, list[Any]]            = {}
    prices:  dict[tuple[str, str], list[Any]] = {}
    for name, variant in zip(names, variants or (), strict=True):
        if variant.get("pop_reports"):
            reports[name] = variant["pop_reports"]
        for price in variant.get("prices") or ():
            prices.setdefault((name, price["type"]), []).append(price)

    emptied = [
        {**variant, "pop_reports": [], "prices": []}
        for variant in variants or ()
    ]
    return {**payload, "variants": emptied}, reports, prices


def join_card(row: Mapping[str, Any]) -> dict[str, Any]:
    """Return the payload `split_card` took apart.

    Raw prices come before graded ones, as the API sends them.
    """
    card: dict[str, Any] = json.loads(row["data"])
    reports = dict(json.loads(row["pop_reports"]))
    prices: dict[str, list[Any]] = {}
    for variant, _, group in sorted(
        json.loads(row["prices"]), key=lambda entry: entry[1], reverse=True,
    ):
        prices.setdefault(variant, []).extend(group)

    if reports or prices:
        for variant in card["variants"]:
            variant["pop_reports"] = reports.get(variant["name"], [])
            variant["prices"]      = prices.get(variant["name"], [])
    return card
