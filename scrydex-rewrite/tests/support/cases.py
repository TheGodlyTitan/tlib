"""Recorded cards reshaped for tests."""
from __future__ import annotations
from typing import TYPE_CHECKING

from .prices import (
    WALK_GRADED_PRICE,
    WALK_RAW_PRICE,
)

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "with_includes",
    "without_includes",
)


def without_includes(card: dict[str, Any]) -> dict[str, Any]:
    """Return a card with empty prices and no ``pop_reports`` per variant."""
    return {
        **card,
        "variants": [
            {
                **{k: v for k, v in variant.items() if k != "pop_reports"},
                "prices": [],
            }
            for variant in card["variants"]
        ],
    }


def with_includes(card: dict[str, Any]) -> dict[str, Any]:
    """Return a card with both price types and empty reports per variant."""
    return {
        **card,
        "variants": [
            {
                **variant,
                "pop_reports": [],
                "prices": [WALK_RAW_PRICE, WALK_GRADED_PRICE],
            }
            for variant in card["variants"]
        ],
    }
