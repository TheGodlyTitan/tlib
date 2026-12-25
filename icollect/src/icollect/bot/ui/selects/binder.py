from __future__ import annotations
from typing import TYPE_CHECKING

from discord import SelectOption

from bot.embeds import plural

from .generics import RowSelect

if TYPE_CHECKING:
    from typing import Sequence
    from bot.icons import IconRegistry
    from api.collection import (
        CollectionHoldings,
        CopyHolding,
    )
    from ..types import (
        ItemCallback,
        BinderScope,
    )


__all__ = (
    "BinderScopeSelect",
    "BinderCopySelect",
)


class BinderCopySelect(RowSelect["CopyHolding"]):
    """
    Picks one copy out of the rows on the current page of the table.

    The value is the copy's tag, which is unique per player and so
    unique within any page of one player's binder. It is also the only
    identifier on the row a player can read, which is what makes a
    stale pick harmless: a tag that no longer resolves is dropped by
    `RowSelect` rather than opening the wrong copy.

    The label reads as the row does
    -------------------------------
    Collector number then print name, matching the two cells a player
    is looking at when they reach for this. The tag is what tells two
    copies of the same print apart, so it leads the subtitle rather
    than the label: a list of five identical labels is unusable, and a
    list of five tags says nothing about what any of them is.
    """

    PLACEHOLDER = "Inspect a copy..."

    def _option(self, row: CopyHolding, /) -> SelectOption:
        card  = row.card
        copy  = row.copy
        grade = copy.grade.short if copy.is_graded else "Ungraded"

        return SelectOption(
            label       = f"#{card.number} • {row.print.name}",
            value       = copy.tag,
            description = f"(#{copy.tag}) · {card.expansion.name} · {grade}",
            emoji       = self._icons.get_card(
                card.supertype,
                card.energy,
                card.subtypes,
            ),
        )


class BinderScopeSelect(RowSelect["BinderScope"]):
    """
    Narrows the table to one series, or to one expansion within it.

    This is what the series and expansion pages of the old walk became.
    Both of them were a page a player had to cross before seeing a
    card; picking a scope here costs the same two clicks and the table
    stays on screen throughout.

    One component, two screens
    --------------------------
    The front page offers one option per series of the category on
    screen; the table offers the level below where the scope sits.
    Neither offers the whole collection. Each page builds its own
    rows, because it is the page that holds the holdings, and both
    hand them here. A scope is a scope whichever screen picked it, so
    there is one select and one callback rather than two of each.

    What this adds is the subtitle, which states the same progress
    figure the table's header shows once a scope is applied.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves each option's icon.
    rows : `Sequence[BinderScope]`
        The scopes to offer, in the order they should read.
    on_click : `ItemCallback[BinderScope]`
        Called with the interaction and the scope that was picked.
    holdings : `CollectionHoldings`
        The collection, for each option's held counts.
    current : `BinderScope`
        The scope in effect, marked as the default so the select opens
        showing where the player is.
    placeholder : `str` | `None`
        Prompt text. Falls back to naming the current scope, which is
        what the table wants; the front page has no scope yet and says
        what picking one does instead.
    row : `int` | `None`
        Component row placement.
    """

    def __init__(
        self,
        icons:       IconRegistry,
        rows:        Sequence[BinderScope],
        on_click:    ItemCallback[BinderScope],
        holdings:    CollectionHoldings,
        current:     BinderScope,
        placeholder: str | None = None,
        row:         int | None = None,
    ) -> None:
        self._holdings = holdings
        self._current  = current

        super().__init__(
            icons       = icons,
            rows        = rows,
            on_click    = on_click,
            placeholder = placeholder or f"Scope: {current.label}",
            row         = row,
        )

    def _option(self, row: BinderScope, /) -> SelectOption:
        return SelectOption(
            label       = self._name(row),
            value       = row.key,
            description = self._summary(row),
            emoji       = self._emoji(row),
            default     = row.key == self._current.key,
        )

    # ── Option Text ───────────────────────────────────────────────────────────

    @staticmethod
    def _name(scope: BinderScope, /) -> str:
        """
        Name one scope as an option, by its level.

        A series says so. The list mixes the two levels — a series and
        its expansions sit in the same select — and "Neo" beside "Neo
        Genesis" and "Neo Discovery" does not say that picking the
        first widens to all three. "Neo Series" does.

        The whole-collection branch is unreachable from either select
        now that the front page lists one category at a time. It is
        kept because `scope.series` is optional and the branch is what
        narrows it, not because anything renders "All Series".

        Only here. The header and the placeholder each name one scope
        with nothing to be confused with, so they read
        `BinderScope.label` as it is.
        """
        if scope.is_all:
            return "All Series"
        if scope.expansion is None:
            return f"{scope.series.name} Series"
        return scope.label

    def _summary(self, scope: BinderScope, /) -> str:
        """
        State what is held under one scope, as the option's subtitle.

        The whole collection has no total to count against, so it reads
        as two plain figures; a series or an expansion reads held
        against total, which is the figure a collector reads a set list
        for.

        "copies" is spelled out rather than taken from
        `embeds.helpers.plural`, which pluralises by appending "s" and
        so would say "copys". The deleted `BinderCardSelect` wrote it
        the same way for the same reason.
        """
        holdings = self._holdings

        if scope.expansion is not None:
            held  = holdings.expansion_by_id(scope.expansion.id)
            total = scope.expansion.card_count
        elif scope.series is not None:
            held  = holdings.series_by_id(scope.series.id)
            total = scope.series.card_count
        else:
            cards  = holdings.card_total
            copies = holdings.copy_total
            unit   = plural(cards, "card")
            return (
                f"{cards} {unit} · "
                f"{copies} {self._copies(copies)}"
            )

        cards  = held.cards if held is not None else 0
        copies = held.copies if held is not None else 0
        unit   = plural(total, "card")
        return (
            f"{cards}/{total} {unit} · "
            f"{copies} {self._copies(copies)}"
        )

    @staticmethod
    def _copies(count: int, /) -> str:
        """Name the copy unit, in the form the count calls for."""
        return "copy" if count == 1 else "copies"

    def _emoji(self, scope: BinderScope, /) -> str:
        """The icon for one scope: its symbol, its mascot, or the shelf."""
        if scope.expansion is not None:
            return self._icons.get_expansion(scope.expansion.id)
        if scope.series is not None:
            return self._icons.get_mascot(scope.series.id)
        return self._icons.get_ui("library_big")
