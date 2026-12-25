from __future__ import annotations
from typing import TYPE_CHECKING

from discord import SelectOption

from .generics import RowSelect

if TYPE_CHECKING:
    from api.content import (
        Expansion,
        Category,
        Series,
        Card,
    )


__all__ = (
    "ExpansionSelect",
    "CategorySelect",
    "ResultSelect",
    "SeriesSelect",
    "CardSelect",
)


class CategorySelect(RowSelect["Category"]):
    """
    Picks a category. Reports the selection; navigates nothing itself.
    """

    PLACEHOLDER = "Select a category..."

    def _option(self, row: Category, /) -> SelectOption:
        return SelectOption(
            label       = row.label,
            value       = row.value,
            description = (
                f"{row.series_count} series · "
                f"{row.expansion_count} expansions · "
                f"{row.card_count} cards"
            ),
            emoji       = self._icons.get_category(row.type),
        )


class SeriesSelect(RowSelect["Series"]):
    """
    Picks a series from the ones on the current page.
    """

    PLACEHOLDER = "Select a series..."

    def _option(self, row: Series, /) -> SelectOption:
        return SelectOption(
            label       = row.name,
            value       = row.id,
            description = (
                f"{row.expansion_count} expansions · "
                f"{row.card_count} cards"
            ),
            emoji       = self._icons.get_mascot(row.id),
        )


class ExpansionSelect(RowSelect["Expansion"]):
    """
    Picks an expansion from the ones on the current page.
    """

    PLACEHOLDER = "Select an expansion..."

    def _option(self, row: Expansion, /) -> SelectOption:
        parts = [f"{row.card_count} cards"]
        if row.has_subsets:
            parts.append(f"{row.subset_count} subsets")

        return SelectOption(
            label       = row.name,
            value       = row.id,
            description = " · ".join(parts),
            emoji       = self._icons.get_expansion(row.id),
        )


class CardSelect(RowSelect["Card"]):
    """
    Picks a card from the ones on the current page.

    Only prints worth mentioning get a subtitle — a card with nothing
    but its primary print says nothing rather than saying "0 variants".
    """

    PLACEHOLDER = "Select a card..."

    def _option(self, row: Card, /) -> SelectOption:
        count = row.variant_print_count

        return SelectOption(
            label       = f"#{row.number} • {row.name}",
            value       = row.id,
            description = (
                f"+{count} {'variant' if count == 1 else 'variants'}"
                if count else None
            ),
            emoji       = self._icons.get_card(
                row.supertype,
                row.energy,
                row.subtypes,
            ),
        )


class ResultSelect(RowSelect["Card"]):
    """
    Picks a card from the search results.

    The one card select whose rows are picked by a database query rather
    than read off the catalog, and only the matched page of them is ever
    held. The subtitle names the set because a find spans every
    expansion, so a collector number alone does not say which `#1` this
    is.
    """

    PLACEHOLDER = "Select a card..."

    def _option(self, row: Card, /) -> SelectOption:
        return SelectOption(
            label       = f"#{row.number} • {row.name}",
            value       = row.id,
            description = row.set.name,
            emoji       = self._icons.get_card(
                row.supertype,
                row.energy,
                row.subtypes,
            ),
        )
