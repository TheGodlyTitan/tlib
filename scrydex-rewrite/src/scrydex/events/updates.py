"""The events that say stored data has changed.

They name the expansions and never the new values, which cost a credit.
"""
from __future__ import annotations
from typing import ClassVar

from scrydex.lib import PriceType

from .event import Event


__all__ = (
    "PopulationUpdate",
    "PriceUpdate",
)


class PriceUpdate(Event):
    """Market prices changed.

    Attributes
    ----------
    type : `PriceType`
        Whether raw or graded prices changed.
    expansion_ids : `list[str]`
        The expansions with at least one card whose price changed.
    """

    HANDLER: ClassVar[str] = "on_price_update"

    type:          PriceType
    expansion_ids: list[str] = []

    def handlers(self) -> tuple[str, ...]:
        """Return each handler name it is for, the most specific first."""
        return (f"on_{self.type.value}_price_update", *super().handlers())


class PopulationUpdate(Event):
    """Population reports changed.

    Attributes
    ----------
    expansion_ids : `list[str]`
        The expansions with at least one card whose report changed.
    """

    HANDLER: ClassVar[str] = "on_pop_report_update"

    expansion_ids: list[str] = []
