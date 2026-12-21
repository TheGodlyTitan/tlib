from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field
import logging

from ..config import FilterScope
from ..utils import normalize

from .rate import PrintRate, SetRate
from .result import WalkResult

if TYPE_CHECKING:
    from lib.enums import CardRarity
    from api.content import (
        Expansion,
        Catalog,
        Series,
        Print,
        Card,
        Set,
    )
    from ..config import PoolDefinition, PoolFilter


__all__ = (
    "RateWalker",
)


LOG = logging.getLogger(__name__)


type _Filters = tuple[PoolFilter | None, PoolFilter | None]


@dataclass(slots=True)
class _Walk:
    """
    One walk's invariants and its two output lists.

    Everything here is fixed for the whole pass or accumulated by it. The
    per-node rates travel as plain parameters instead, which is why v1's
    `WalkContext` is gone: it packed both together, so descending one
    level meant `dataclasses.replace`-ing a ten-field object — one fresh
    allocation per series, expansion, set, rarity and card in the catalog,
    per pool, to carry five floats.
    """

    defn:   PoolDefinition
    prints: list[PrintRate] = field(default_factory=list)
    sets:   list[SetRate]   = field(default_factory=list)


class RateWalker:
    """
    Walks the catalog once for a given `PoolDefinition`, applying its
    include/exclude filters, and returns every eligible print's
    `PrintRate` plus every visited set's `SetRate`.

    The single source of truth for pool eligibility and rate computation.
    It knows nothing of building or reporting — both consume its result.

    Walking the graph
    -----------------
    Descent is by attribute: `store.series_list`, then `series.expansions`,
    `expansion.sets`, `set.rarities`, `set.cards_by_rarity(...)`,
    `card.prints`. v1 asked the store at every level instead
    (`get_expansion_list(series_id=...)`, `get_set_list(expansion_id=...)`),
    which cache v2 no longer offers and which re-derived a relationship the
    graph already holds.

    Pruning
    -------
    Filters are resolved on the way down, not at the leaf. At each level
    both filters are narrowed against that node (see `_narrow`), with three
    possible outcomes: the subtree is skipped entirely, a filter is
    discharged because it can no longer change any verdict below, or it is
    carried deeper. A pool pinned to one series therefore reads one
    series' subtree rather than reading the whole catalog and rejecting
    every other print individually, which is what v1 did — for every pool,
    every startup.
    """

    def __init__(self, store: Catalog) -> None:
        self._store = store

    # ── Public ────────────────────────────────────────────────────────────────

    def walk(self, defn: PoolDefinition) -> WalkResult:
        """
        Walk the catalog for `defn`.

        Parameters
        ----------
        defn : `PoolDefinition`
            The pool to walk — its include/exclude filters determine which
            prints end up eligible.

        Returns
        -------
        `WalkResult`
            Every eligible print's rate breakdown, plus every visited
            set's.
        """
        walk = _Walk(defn=defn)

        include = defn.include
        # An empty exclude removes nothing, so it is dropped here rather
        # than re-tested per print as "is this filter worth applying".
        exclude = None if defn.exclude.is_empty else defn.exclude

        series_list = self._store.series_list
        total = sum(s.weight for s in series_list)

        for series in series_list:
            self._walk_series(
                series,
                normalize(series.weight, total),
                include, exclude, walk,
            )

        LOG.debug(
            "Walked pool %r: %d eligible print(s) across %d set(s)",
            defn.id, len(walk.prints), len(walk.sets),
        )
        return WalkResult(prints=tuple(walk.prints), sets=tuple(walk.sets))

    # ── Hierarchy ─────────────────────────────────────────────────────────────

    def _walk_series(
        self,
        series:  Series,
        rate:    float,
        include: PoolFilter | None,
        exclude: PoolFilter | None,
        walk:    _Walk,
    ) -> None:
        """Descend into every expansion under `series`, if it qualifies."""
        narrowed = self._narrow(
            include, exclude,
            include_admits = include is None or include.admits_series(series),
            exclude_admits = exclude is None or exclude.admits_series(series),
            scope          = FilterScope.SERIES,
        )
        if narrowed is None:
            return
        include, exclude = narrowed

        total = sum(e.weight for e in series.expansions)
        for expansion in series.expansions:
            self._walk_expansion(
                expansion,
                rate,
                normalize(expansion.weight, total),
                include, exclude, walk,
            )

    def _walk_expansion(
        self,
        expansion: Expansion,
        rate:      float,
        own:       float,
        include:   PoolFilter | None,
        exclude:   PoolFilter | None,
        walk:      _Walk,
    ) -> None:
        """Descend into every set under `expansion`, if it qualifies."""
        narrowed = self._narrow(
            include, exclude,
            include_admits = include is None or include.admits_expansion(expansion),
            exclude_admits = exclude is None or exclude.admits_expansion(expansion),
            scope          = FilterScope.EXPANSION,
        )
        if narrowed is None:
            return
        include, exclude = narrowed

        total = sum(s.weight for s in expansion.sets)
        for set in expansion.sets:
            self._walk_set(
                set,
                rate * own,
                own,
                normalize(set.weight, total),
                include, exclude, walk,
            )

    def _walk_set(
        self,
        set:           Set,
        rate:          float,
        expansion_own: float,
        own:           float,
        include:       PoolFilter | None,
        exclude:       PoolFilter | None,
        walk:          _Walk,
    ) -> None:
        """
        Record `set`'s rate, then descend into every rarity it configures.

        The `SetRate` is recorded only for a set the walk actually
        descends into. A set skipped by a filter contributes no prints, so
        v1's behavior of recording every set in the catalog only ever gave
        the reporter rows it then filtered back out.
        """
        narrowed = self._narrow(
            include, exclude,
            include_admits = include is None or include.admits_set(set),
            exclude_admits = exclude is None or exclude.admits_set(set),
            scope          = FilterScope.SET,
        )
        if narrowed is None:
            return
        include, exclude = narrowed

        rate = rate * own
        walk.sets.append(SetRate(
            set_id         = set.id,
            expansion_id   = set.expansion_id,
            series_id      = set.series_id,
            name           = set.name,
            expansion_rate = own,
            series_rate    = expansion_own * own,
            global_rate    = rate,
        ))

        for rarity, chance in set.rarities.items():
            # Rarity is a card field, so it cannot discharge the card-level
            # filter — but an include that names rarities rules out a whole
            # bucket before any of its cards are read.
            if include is not None and not include.admits_rarity(rarity):
                continue
            self._walk_rarity(set, rarity, chance, rate, include, exclude, walk)

    def _walk_rarity(
        self,
        set:     Set,
        rarity:  CardRarity,
        chance:  float,
        rate:    float,
        include: PoolFilter | None,
        exclude: PoolFilter | None,
        walk:    _Walk,
    ) -> None:
        """Descend into every card `set` holds at `rarity`."""
        own   = chance / 100.0
        cards = set.cards_by_rarity(rarity)
        total = sum(c.weight for c in cards)

        for card in cards:
            self._walk_card(
                card,
                rate * own,
                own,
                normalize(card.weight, total),
                include, exclude, walk,
            )

    def _walk_card(
        self,
        card:        Card,
        rate:        float,
        rarity_own:  float,
        own:         float,
        include:     PoolFilter | None,
        exclude:     PoolFilter | None,
        walk:        _Walk,
    ) -> None:
        """Descend into every print on `card`, if it qualifies."""
        narrowed = self._narrow(
            include, exclude,
            include_admits = include is None or include.admits_card(card),
            exclude_admits = exclude is None or exclude.admits_card(card),
            scope          = FilterScope.CARD,
        )
        if narrowed is None:
            return
        include, exclude = narrowed

        for print in card.prints:
            self._walk_print(
                print,
                rate * own,
                rarity_own,
                own,
                include, exclude, walk,
            )

    def _walk_print(
        self,
        print:      Print,
        rate:       float,
        rarity_own: float,
        card_own:   float,
        include:    PoolFilter | None,
        exclude:    PoolFilter | None,
        walk:       _Walk,
    ) -> None:
        """Record `print`'s rate, if it is eligible for this pool."""
        if not self._is_eligible(print, include, exclude, walk.defn):
            return

        own = print.chance / 100.0
        walk.prints.append(PrintRate(
            print_id     = print.id,
            card_id      = print.card_id,
            name         = print.name,
            rarity       = print.card.rarity,
            set_id       = print.set_id,
            expansion_id = print.expansion_id,
            series_id    = print.series_id,
            card_rate    = own,
            rarity_rate  = card_own * own,
            set_rate     = rarity_own * card_own * own,
            global_rate  = rate * own,
        ))

    # ── Eligibility ───────────────────────────────────────────────────────────

    def _narrow(
        self,
        include: PoolFilter | None,
        exclude: PoolFilter | None,
        *,
        include_admits: bool,
        exclude_admits: bool,
        scope:          FilterScope,
    ) -> _Filters | None:
        """
        Narrow both filters against one level's verdict.

        Four cases, and every one of them is decided here rather than at
        the print leaf:

        - include rejects this node — nothing below it can get in, so the
          subtree is skipped.
        - include admits it and has nothing left to ask — discharged, and
          not re-tested for any print below.
        - exclude cannot match this node — it can no longer match anything
          below either, so it is discharged too.
        - exclude matches and has nothing left to ask — the whole subtree
          is excluded, and is skipped.

        Parameters
        ----------
        include, exclude : `PoolFilter` | `None`
            The filters still in force, as narrowed by the levels above.
        include_admits, exclude_admits : `bool`
            Each filter's verdict on this node, at this level only.
        scope : `FilterScope`
            The level just decided.

        Returns
        -------
        `tuple[PoolFilter | None, PoolFilter | None]` | `None`
            The filters to carry deeper, or None if this subtree is
            already settled and should be skipped.
        """
        if include is not None:
            if not include_admits:
                return None
            if include.settles_by(scope):
                include = None

        if exclude is not None:
            if not exclude_admits:
                exclude = None
            elif exclude.settles_by(scope):
                return None

        return include, exclude

    def _is_eligible(
        self,
        print:   Print,
        include: PoolFilter | None,
        exclude: PoolFilter | None,
        defn:    PoolDefinition,
    ) -> bool:
        """
        True if this print belongs in `defn`'s pool.

        Only print-level fields are left to test. A filter still in force
        at the leaf has been admitted at every level above — that is what
        carrying it here means — so anything undecided is by definition a
        print field.
        """
        reason = None

        if include is not None and not include.admits_print(print):
            reason = "failed include"
        elif exclude is not None and exclude.admits_print(print):
            reason = "matched exclude"

        if defn.debug:
            verdict = "REJECT" if reason else "ACCEPT"
            suffix  = f" — {reason}" if reason else ""
            LOG.debug("[%s] %s%s", verdict, print.id, suffix)

        return reason is None
