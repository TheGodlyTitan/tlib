from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
import logging

from .types import (
    ExpansionHolding,
    SeriesHolding,
    CardHolding,
    CopyHolding,
)

if TYPE_CHECKING:
    from typing import (
        Sequence,
        Mapping,
    )
    from datetime import date, datetime
    from database.models import CardCopy
    from lib.types import (
        ExpansionID,
        SeriesID,
        PrintID,
        CardID,
    )
    from api.content import (
        Expansion,
        Catalog,
        Card,
    )


__all__ = (
    "CollectionHoldings",
)


LOG = logging.getLogger(__name__)

type _SeriesExpansions = dict[SeriesID, dict[ExpansionID, Expansion]]
"""The expansions found under each series, while holdings are assembled."""


# ── Ordering ──────────────────────────────────────────────────────────────────

# `CatalogBuilder` sorts series and expansions by `(release_date, id)` at
# build time. Holdings arrive in whatever order the database grouped
# them, so these put each level back into that same order rather than
# inventing a second one.

def _series_order(row: SeriesHolding) -> tuple[date, SeriesID]:
    """Sort key placing a series where the catalog places it."""
    return (row.series.release_date, row.series.id)


def _expansion_order(row: ExpansionHolding) -> tuple[date, ExpansionID]:
    """Sort key placing an expansion where the catalog places it."""
    return (row.expansion.release_date, row.expansion.id)


# The flat copy list has no catalog order to inherit — a copy is the
# player's, not the game's — so it takes the one the table defaults to.
# Sorted under `reverse=True`, so the tag breaks a tie the other way
# too: tags ascend with issuance, which is the same direction the
# timestamp does when two copies share a second.

def _copy_order(row: CopyHolding) -> tuple[datetime, str]:
    """Sort key placing a copy newest first, reversed."""
    return (row.copy.obtained_at, row.copy.tag)


# ── Holdings ──────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class CollectionHoldings:
    """
    One player's whole collection, resolved against the catalog.

    Built once from a single read and then only read, so every screen
    in the binder is a mapping hit rather than a query or a scan. Every
    tally above a copy is computed during that build: copies group into
    prints, prints into cards, cards into expansions and series.

    Attributes
    ----------
    series : `tuple[SeriesHolding, ...]`
        Every series the player holds a card in, oldest first.
    copies : `tuple[CopyHolding, ...]`
        Every copy the player owns, newest first — the binder table's
        own rows, before any filter or sort the player applies.
    prints_held : `frozenset[PrintID]`
        Every print held at least once. Progress against a defined
        group of prints is `len(scope & prints_held) / len(scope)` with
        no further read, and collection completion is specified against
        that and nothing else here.
    copy_total : `int`
        Copies held across the whole collection.
    card_total : `int`
        Distinct cards held across the whole collection.
    """

    series:      tuple[SeriesHolding, ...]
    copies:      tuple[CopyHolding, ...]
    prints_held: frozenset[PrintID]
    copy_total:  int
    card_total:  int

    _expansions: Mapping[SeriesID, tuple[ExpansionHolding, ...]]
    _cards:      Mapping[ExpansionID, tuple[CardHolding, ...]]
    _by_card:    Mapping[CardID, CardHolding]
    _by_series:  Mapping[SeriesID, SeriesHolding]
    _by_expn:    Mapping[ExpansionID, ExpansionHolding]

    # ── Construction ──────────────────────────────────────────────────────────

    @classmethod
    def build(
        cls,
        copies:  Sequence[CardCopy],
        catalog: Catalog,
    ) -> CollectionHoldings:
        """
        Assemble holdings from a player's copies.

        A copy whose print the catalog cannot resolve is dropped and
        logged: the catalog is built once at startup, so a print synced
        since then is absent from it. The copy stays in the table and
        reappears once the catalog is rebuilt.

        Parameters
        ----------
        copies : `Sequence[CardCopy]`
            Every copy the player owns. Order is not relied on.
        catalog : `Catalog`
            The catalog, for resolving a print to its card.

        Returns
        -------
        `CollectionHoldings`
            The assembled holdings. An empty `copies`, or one holding
            nothing the catalog can resolve, gives holdings whose
            `is_empty` is True.
        """
        held:  dict[CardID, dict[PrintID, int]] = {}
        cards: dict[CardID, Card]               = {}
        owned: list[CopyHolding]                = []

        for copy in copies:
            print_ = catalog.print(copy.print_id)
            if print_ is None:
                LOG.debug(
                    "Dropping copy %r: print %r is not in the current catalog.",
                    copy.tag, copy.print_id,
                )
                continue

            card   = print_.card
            prints = held.setdefault(card.id, {})

            prints[print_.id] = prints.get(print_.id, 0) + 1
            cards[card.id]    = card
            owned.append(CopyHolding(copy=copy, print=print_))

        owned.sort(key=_copy_order, reverse=True)

        return cls._assemble(held, cards, tuple(owned))

    @classmethod
    def _assemble(
        cls,
        held:   Mapping[CardID, Mapping[PrintID, int]],
        cards:  Mapping[CardID, Card],
        copies: tuple[CopyHolding, ...],
    ) -> CollectionHoldings:
        """
        Group resolved cards into expansions and series, in catalog
        order.

        Takes the cards `build` already resolved, so nothing here
        touches the catalog again.

        Parameters
        ----------
        held : `Mapping[CardID, Mapping[PrintID, int]]`
            Copies per print, grouped by the card the print belongs to.
        cards : `Mapping[CardID, Card]`
            The resolved card for each key of `held`.
        copies : `tuple[CopyHolding, ...]`
            The flat copy list, already sorted. Passed through rather
            than rebuilt, since the tallies above it carry no copy.

        Returns
        -------
        `CollectionHoldings`
            The assembled holdings.
        """
        by_expansion: dict[ExpansionID, list[CardHolding]] = {}
        by_card:      dict[CardID, CardHolding]            = {}
        expansions:   _SeriesExpansions                    = {}

        for card_id, prints in held.items():
            card    = cards[card_id]
            holding = cls._card_holding(card, prints)

            by_card[card_id] = holding

            expansion = card.expansion
            by_expansion.setdefault(expansion.id, []).append(holding)
            expansions.setdefault(card.series_id, {})[expansion.id] = expansion

        card_rows = {
            expansion_id: cls._in_collector_order(rows)
            for expansion_id, rows in by_expansion.items()
        }

        expansion_rows: dict[SeriesID, tuple[ExpansionHolding, ...]] = {}
        series_rows:    list[SeriesHolding] = []

        for series_id, found in expansions.items():
            rows = sorted(
                (
                    cls._expansion_holding(expansion, card_rows[expansion.id])
                    for expansion in found.values()
                ),
                key = _expansion_order,
            )
            expansion_rows[series_id] = tuple(rows)
            series_rows.append(cls._series_holding(rows))

        series_rows.sort(key=_series_order)

        return cls(
            series      = tuple(series_rows),
            copies      = copies,
            prints_held = frozenset(
                print_id for prints in held.values() for print_id in prints
            ),
            copy_total  = sum(row.copies for row in series_rows),
            card_total  = len(by_card),
            _expansions = expansion_rows,
            _cards      = card_rows,
            _by_card    = by_card,
            _by_series  = {row.series.id: row for row in series_rows},
            _by_expn    = {
                row.expansion.id: row
                for rows in expansion_rows.values()
                for row in rows
            },
        )

    @staticmethod
    def _in_collector_order(
        rows: Sequence[CardHolding],
    ) -> tuple[CardHolding, ...]:
        """
        Put one expansion's held cards back into collector order.

        Sorted by each card's position in its expansion's own `cards`
        tuple, which `CatalogBuilder` already sorted. Reusing that
        position keeps the collector-number parsing in one place: a
        number is not always numeric, "SWSH284" and "TG12" are both
        real.

        Parameters
        ----------
        rows : `Sequence[CardHolding]`
            Held cards, all from the same expansion. Never empty.

        Returns
        -------
        `tuple[CardHolding, ...]`
            The same rows in collector order.
        """
        positions = {
            card.id: index
            for index, card in enumerate(rows[0].card.expansion.cards)
        }
        end = len(positions)
        return tuple(
            sorted(rows, key=lambda row: positions.get(row.card.id, end)),
        )

    @staticmethod
    def _card_holding(
        card:   Card,
        prints: Mapping[PrintID, int],
    ) -> CardHolding:
        """
        Pair every print of a card with how many are held.

        Walks the card's own prints rather than the held ones, which
        puts an unheld print on the page at zero and fixes the order:
        primary print first, then variants as the catalog holds them. A
        card with no primary print — one that exists only as variants —
        falls back to its prints as they are.

        Parameters
        ----------
        prints : `Mapping[PrintID, int]`
            Copies held, keyed by print. Unheld prints are absent.

        Returns
        -------
        `CardHolding`
            The holding, covering every print of the card.
        """
        ordered = card.prints
        if card.primary_print is not None:
            ordered = (card.primary_print, *card.variant_prints)

        return CardHolding(
            card   = card,
            copies = sum(prints.values()),
            prints = tuple(
                (print_, prints.get(print_.id, 0)) for print_ in ordered
            ),
        )

    @staticmethod
    def _expansion_holding(
        expansion: Expansion,
        cards:     Sequence[CardHolding],
    ) -> ExpansionHolding:
        """Tally one expansion from the cards held within it."""
        return ExpansionHolding(
            expansion = expansion,
            copies    = sum(card.copies for card in cards),
            cards     = len(cards),
        )

    @staticmethod
    def _series_holding(
        expansions: Sequence[ExpansionHolding],
    ) -> SeriesHolding:
        """
        Tally one series from the expansions held within it.

        Every expansion must belong to the same series, which is read
        off the first of them.
        """
        return SeriesHolding(
            series = expansions[0].expansion.series,
            copies = sum(row.copies for row in expansions),
            cards  = sum(row.cards for row in expansions),
        )

    # ── Reads ─────────────────────────────────────────────────────────────────

    @property
    def is_empty(self) -> bool:
        """Whether the player holds nothing the catalog can resolve."""
        return not self.series

    def expansions(
        self,
        series_id: SeriesID,
        /,
    ) -> tuple[ExpansionHolding, ...]:
        """
        Return the expansions a player holds cards in, within one series.

        Returns
        -------
        `tuple[ExpansionHolding, ...]`
            The expansions, oldest first. Empty when the player holds
            nothing in that series.
        """
        return self._expansions.get(series_id, ())

    def cards(self, expansion_id: ExpansionID, /) -> tuple[CardHolding, ...]:
        """
        Return the cards a player holds within one expansion.

        Returns
        -------
        `tuple[CardHolding, ...]`
            The cards, in collector order. Empty when the player holds
            nothing in that expansion.
        """
        return self._cards.get(expansion_id, ())

    def card(self, card_id: CardID, /) -> CardHolding | None:
        """
        Return what a player holds of one card.

        Returns
        -------
        `CardHolding` | `None`
            The holding, or `None` when the player holds no copy of
            that card.
        """
        return self._by_card.get(card_id)

    def series_by_id(self, series_id: SeriesID, /) -> SeriesHolding | None:
        """
        Return what a player holds within one series.

        Returns
        -------
        `SeriesHolding` | `None`
            The holding, or `None` when the player holds nothing there.
        """
        return self._by_series.get(series_id)

    def expansion_by_id(
        self,
        expansion_id: ExpansionID,
        /,
    ) -> ExpansionHolding | None:
        """
        Return what a player holds within one expansion.

        Returns
        -------
        `ExpansionHolding` | `None`
            The holding, or `None` when the player holds nothing there.
        """
        return self._by_expn.get(expansion_id)
