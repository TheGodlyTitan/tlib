from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field
import logging

from .models import CardStats, PrintStats

if TYPE_CHECKING:
    from typing import Mapping
    from datetime import date
    from lib.enums import (
        SeriesCategory,
        SeriesEra,
        ExpansionType,
        CardSupertype,
        CardSubtypes,
        CardEnergy,
        CardRarity,
        PrintFlags,
    )
    from lib.types import (
        SeriesID,
        ExpansionID,
        SetID,
        CardID,
        PrintID,
    )
    from .index import Index, SearchIndex
    from .models import (
        Category,
        Series,
        Expansion,
        Set,
        Card,
        Print,
    )


__all__ = (
    "Catalog",
)


LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Catalog:
    """
    The read-only in-memory catalog, built once at startup.

    Two access routes, and the distinction is the whole design:

    - **By ID** — `store.card(card_id)`. An O(1) dict hit into a flat
      map. Every level has one.
    - **By dimension** — `store.cards_by_rarity(rarity)`. An O(1) hit
      into an index prepared at build time.

    Anything narrower is reached through the object graph rather than
    through the store: `store.set(set_id).rare_cards`, or
    `card.set.expansion.series`. The store exists to get you *into* the
    graph; once you are in it, you never come back out for a lookup.

    Frozen with slots, holding read-only mappings and tuples throughout.
    Nothing in the catalog can be mutated after build — a cache that
    anything can write to is a cache nobody can reason about.

    Attributes
    ----------
    categories, series, expansions, sets, cards, prints
        Flat ID-keyed maps, one per level. Read-only.
    built_at : `date`
        When this store was built.
    build_ms : `float`
        How long the build took, in milliseconds.
    """

    # ── Flat Maps ─────────────────────────────────────────────────────────────

    categories: Mapping[SeriesCategory, Category]
    series:     Mapping[SeriesID, Series]
    expansions: Mapping[ExpansionID, Expansion]
    sets:       Mapping[SetID, Set]
    cards:      Mapping[CardID, Card]
    prints:     Mapping[PrintID, Print]

    # ── Indexes ───────────────────────────────────────────────────────────────

    cards_by_rarity_index:    Index[CardRarity, Card]
    cards_by_supertype_index: Index[CardSupertype, Card]
    cards_by_energy_index:    Index[CardEnergy, Card]
    cards_by_subtype_index:   Index[CardSubtypes, Card]
    cards_by_artist_index:    Index[str, Card]
    cards_by_pokedex_index:   Index[int, Card]
    prints_by_variant_index:  Index[str | None, Print]

    series_search:    SearchIndex[Series]
    expansion_search: SearchIndex[Expansion]
    set_search:       SearchIndex[Set]
    card_search:      SearchIndex[Card]

    # ── Metadata ──────────────────────────────────────────────────────────────

    built_at: date
    build_ms: float
    size_mb:  float | None = None

    card_stats:  CardStats  = field(default_factory=CardStats)
    print_stats: PrintStats = field(default_factory=PrintStats)

    # ── Lookups ───────────────────────────────────────────────────────────────

    def category(self, category: SeriesCategory, /) -> Category | None:
        """
        Return a category by type, or None if the catalog has none.

        Parameters
        ----------
        category : `SeriesCategory`
            The category to look up.

        Returns
        -------
        `Category` | `None`
            The category, or None.
        """
        return self.categories.get(category)

    def series_by_id(self, series_id: SeriesID, /) -> Series | None:
        """
        Return a series by ID, or None if it is not in the catalog.

        Parameters
        ----------
        series_id : `SeriesID`
            The series to look up.

        Returns
        -------
        `Series` | `None`
            The series, or None.
        """
        return self.series.get(series_id)

    def expansion(self, expansion_id: ExpansionID, /) -> Expansion | None:
        """
        Return an expansion by ID, or None if it is not in the catalog.

        Parameters
        ----------
        expansion_id : `ExpansionID`
            The expansion to look up.

        Returns
        -------
        `Expansion` | `None`
            The expansion, or None.
        """
        return self.expansions.get(expansion_id)

    def set(self, set_id: SetID, /) -> Set | None:
        """
        Return a set by ID, or None if it is not in the catalog.

        Parameters
        ----------
        set_id : `SetID`
            The set to look up.

        Returns
        -------
        `Set` | `None`
            The set, or None.
        """
        return self.sets.get(set_id)

    def card(self, card_id: CardID, /) -> Card | None:
        """
        Return a card by ID, or None if it is not in the catalog.

        Parameters
        ----------
        card_id : `CardID`
            The card to look up.

        Returns
        -------
        `Card` | `None`
            The card, or None.
        """
        return self.cards.get(card_id)

    def print(self, print_id: PrintID, /) -> Print | None:
        """
        Return a print by ID, or None if it is not in the catalog.

        Parameters
        ----------
        print_id : `PrintID`
            The print to look up.

        Returns
        -------
        `Print` | `None`
            The print, or None.
        """
        return self.prints.get(print_id)

    # ── Collections ───────────────────────────────────────────────────────────

    @property
    def category_list(self) -> tuple[Category, ...]:
        """Every category in the catalog."""
        return tuple(self.categories.values())

    @property
    def series_list(self) -> tuple[Series, ...]:
        """Every series in the catalog, oldest first."""
        return tuple(self.series.values())

    @property
    def expansion_list(self) -> tuple[Expansion, ...]:
        """Every expansion in the catalog, oldest first."""
        return tuple(self.expansions.values())

    @property
    def set_list(self) -> tuple[Set, ...]:
        """Every set in the catalog."""
        return tuple(self.sets.values())

    @property
    def card_list(self) -> tuple[Card, ...]:
        """Every card in the catalog."""
        return tuple(self.cards.values())

    @property
    def print_list(self) -> tuple[Print, ...]:
        """Every print in the catalog."""
        return tuple(self.prints.values())

    # ── Indexed Queries ───────────────────────────────────────────────────────

    def cards_by_rarity(self, rarity: CardRarity, /) -> tuple[Card, ...]:
        """
        Every card at the given rarity, catalog-wide. O(1).

        Parameters
        ----------
        rarity : `CardRarity`
            The rarity to look up.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards, or an empty tuple.
        """
        return self.cards_by_rarity_index[rarity]

    def cards_by_supertype(
        self,
        supertype: CardSupertype,
        /,
    ) -> tuple[Card, ...]:
        """
        Every card of the given supertype, catalog-wide. O(1).

        Parameters
        ----------
        supertype : `CardSupertype`
            The supertype to look up.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards, or an empty tuple.
        """
        return self.cards_by_supertype_index[supertype]

    def cards_by_energy(self, energy: CardEnergy, /) -> tuple[Card, ...]:
        """
        Every card carrying the given energy type, catalog-wide. O(1).

        Takes a single energy type, not a combination — the index holds
        one bucket per individual type, and a dual-type card appears in
        both. For "any of these types", union the results or use a
        container's `cards_by_energy`, which accepts a bitmask.

        Parameters
        ----------
        energy : `CardEnergy`
            The single energy type to look up.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards, or an empty tuple.
        """
        return self.cards_by_energy_index[energy]

    def cards_by_subtype(
        self,
        subtype: CardSubtypes,
        /,
    ) -> tuple[Card, ...]:
        """
        Every card carrying the given subtype, catalog-wide. O(1).

        As with energy, one bucket per individual subtype.

        Parameters
        ----------
        subtype : `CardSubtypes`
            The single subtype to look up.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards, or an empty tuple.
        """
        return self.cards_by_subtype_index[subtype]

    def cards_by_artist(self, artist: str, /) -> tuple[Card, ...]:
        """
        Every card by the given artist, catalog-wide. O(1).

        Parameters
        ----------
        artist : `str`
            The artist name, matched exactly.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards, or an empty tuple.
        """
        return self.cards_by_artist_index[artist]

    def cards_by_pokedex(self, number: int, /) -> tuple[Card, ...]:
        """
        Every card featuring the given Pokedex number, catalog-wide. O(1).

        Parameters
        ----------
        number : `int`
            The Pokedex number to look up.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards, or an empty tuple.
        """
        return self.cards_by_pokedex_index[number]

    def prints_by_variant(
        self,
        variant: str | None,
        /,
    ) -> tuple[Print, ...]:
        """
        Every print with the given variant label, catalog-wide. O(1).

        Parameters
        ----------
        variant : `str` | `None`
            The label to look up. None returns every primary print.

        Returns
        -------
        `tuple[Print, ...]`
            Matching prints, or an empty tuple.
        """
        return self.prints_by_variant_index[variant]

    def prints_by_flags(
        self,
        flags: PrintFlags,
        /, *,
        strict: bool = False,
    ) -> tuple[Print, ...]:
        """
        Every print matching the given flags, catalog-wide.

        Not indexed: flags are a bitmask queried by overlap, so there is
        no finite key set to bucket by. This is an O(n) scan over prints
        — the one dimension where that is unavoidable.

        Parameters
        ----------
        flags : `PrintFlags`
            The bitmask to test against.
        strict : `bool`
            True requires an exact match; False matches any overlap.

        Returns
        -------
        `tuple[Print, ...]`
            Matching prints, or an empty tuple.
        """
        return tuple(
            p for p in self.prints.values() if p.has_flags(flags, strict=strict)
        )

    # ── Filtered Queries ──────────────────────────────────────────────────────

    def find_series(
        self,
        *,
        category:        SeriesCategory | None = None,
        era:             SeriesEra | None = None,
        released_before: date | None = None,
        released_after:  date | None = None,
    ) -> tuple[Series, ...]:
        """
        Return series matching every supplied filter.

        Parameters
        ----------
        category : `SeriesCategory` | `None`
            Restrict to one category.
        era : `SeriesEra` | `None`
            Restrict to one era.
        released_before, released_after : `date` | `None`
            Restrict to a release window, exclusive at both ends.

        Returns
        -------
        `tuple[Series, ...]`
            Matching series, oldest first.
        """
        result = self.series.values()

        if category is not None:
            result = (s for s in result if s.category_type is category)
        if era is not None:
            result = (s for s in result if s.era is era)
        if released_before is not None:
            result = (s for s in result if s.release_date < released_before)
        if released_after is not None:
            result = (s for s in result if s.release_date > released_after)

        return tuple(result)

    def find_expansions(
        self,
        *,
        series_id:       SeriesID | None = None,
        type:            ExpansionType | None = None,
        released_before: date | None = None,
        released_after:  date | None = None,
    ) -> tuple[Expansion, ...]:
        """
        Return expansions matching every supplied filter.

        Scoping to a single series is better done through the graph —
        `store.series_by_id(sid).expansions` is O(1) where this is O(n).
        The filter is kept for callers combining it with others.

        Parameters
        ----------
        series_id : `SeriesID` | `None`
            Restrict to one series.
        type : `ExpansionType` | `None`
            Restrict to one expansion type.
        released_before, released_after : `date` | `None`
            Restrict to a release window, exclusive at both ends.

        Returns
        -------
        `tuple[Expansion, ...]`
            Matching expansions, oldest first.
        """
        result = self.expansions.values()

        if series_id is not None:
            result = (e for e in result if e.series_id == series_id)
        if type is not None:
            result = (e for e in result if e.type is type)
        if released_before is not None:
            result = (e for e in result if e.release_date < released_before)
        if released_after is not None:
            result = (e for e in result if e.release_date > released_after)

        return tuple(result)

    def find_sets(
        self,
        *,
        expansion_id: ExpansionID | None = None,
        series_id:    SeriesID | None = None,
        is_subset:    bool | None = None,
        rarity:       CardRarity | None = None,
    ) -> tuple[Set, ...]:
        """
        Return sets matching every supplied filter.

        Parameters
        ----------
        expansion_id : `ExpansionID` | `None`
            Restrict to one expansion.
        series_id : `SeriesID` | `None`
            Restrict to one series.
        is_subset : `bool` | `None`
            True for subsets only, False for primary sets only.
        rarity : `CardRarity` | `None`
            Restrict to sets that configure a chance for this rarity.

        Returns
        -------
        `tuple[Set, ...]`
            Matching sets.
        """
        result = self.sets.values()

        if expansion_id is not None:
            result = (s for s in result if s.expansion_id == expansion_id)
        if series_id is not None:
            result = (s for s in result if s.series_id == series_id)
        if is_subset is not None:
            result = (s for s in result if s.is_subset is is_subset)
        if rarity is not None:
            result = (s for s in result if rarity in s.rarities)

        return tuple(result)

    def find_cards(
        self,
        *,
        name:         str | None = None,
        set_id:       SetID | None = None,
        expansion_id: ExpansionID | None = None,
        series_id:    SeriesID | None = None,
        supertype:    CardSupertype | None = None,
        energy:       CardEnergy | None = None,
        subtypes:     CardSubtypes | None = None,
        rarity:       CardRarity | None = None,
        is_secret:    bool | None = None,
        pokedex:      int | None = None,
        number:       str | None = None,
        artist:       str | None = None,
    ) -> tuple[Card, ...]:
        """
        Return cards matching every supplied filter, AND-ed together.

        Starts from the narrowest indexed or graph-reachable filter given
        rather than always scanning all cards, so a query pinned to a set
        or a rarity costs a lookup plus a scan of that bucket instead of
        a scan of the whole catalog. v1 always began from every card.

        Parameters
        ----------
        name : `str` | `None`
            Match the card name through `card_search`, so case and
            accents are folded. Supplying it makes the ranked search
            result the candidate pool, and the returned cards keep that
            ranking rather than catalog order.
        set_id, expansion_id, series_id
            Restrict to one point in the hierarchy.
        supertype : `CardSupertype` | `None`
            Restrict to one supertype.
        energy : `CardEnergy` | `None`
            Restrict to cards sharing at least one energy type.
        subtypes : `CardSubtypes` | `None`
            Restrict to cards sharing at least one subtype.
        rarity : `CardRarity` | `None`
            Restrict to one rarity.
        is_secret : `bool` | `None`
            Restrict to secret or non-secret cards.
        pokedex : `int` | `None`
            Restrict to cards featuring this Pokedex number.
        number : `str` | `None`
            Restrict to this exact collector number.
        artist : `str` | `None`
            Restrict to this artist, matched exactly.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards.
        """
        if name is not None:
            # The search index has already folded and ranked the names,
            # so its result is the pool and the ranking survives the
            # filters below. len(self.cards) rather than
            # len(self.card_list): the same number without building a
            # tuple of every card to count it.
            candidates = self.card_search.search(name, limit=len(self.cards))
        else:
            candidates = self._narrowest_cards(
                set_id       = set_id,
                expansion_id = expansion_id,
                series_id    = series_id,
                rarity       = rarity,
                artist       = artist,
                pokedex      = pokedex,
                supertype    = supertype,
            )

        result = iter(candidates)

        if set_id is not None:
            result = (c for c in result if c.set_id == set_id)
        if expansion_id is not None:
            result = (c for c in result if c.expansion_id == expansion_id)
        if series_id is not None:
            result = (c for c in result if c.series_id == series_id)
        if supertype is not None:
            result = (c for c in result if c.supertype is supertype)
        if energy is not None:
            result = (c for c in result if c.energy & energy)
        if subtypes is not None:
            result = (c for c in result if c.subtypes & subtypes)
        if rarity is not None:
            result = (c for c in result if c.rarity is rarity)
        if is_secret is not None:
            result = (c for c in result if c.is_secret is is_secret)
        if pokedex is not None:
            result = (c for c in result if pokedex in c.pokedex)
        if number is not None:
            result = (c for c in result if c.number == number)
        if artist is not None:
            result = (c for c in result if c.artist == artist)

        return tuple(result)

    def _narrowest_cards(
        self,
        *,
        set_id:       SetID | None,
        expansion_id: ExpansionID | None,
        series_id:    SeriesID | None,
        rarity:       CardRarity | None,
        artist:       str | None,
        pokedex:      int | None,
        supertype:    CardSupertype | None,
    ) -> tuple[Card, ...]:
        """
        Pick the smallest candidate pool that must contain every match.

        Every filter here is an equality or membership test, so any one
        of them alone bounds the result. Choosing the smallest bound
        first is what keeps `find_cards` from scanning the whole catalog
        to answer a question about one set.

        Returns
        -------
        `tuple[Card, ...]`
            The candidate pool. Every card matching the full filter set
            is guaranteed to be in it.
        """
        pools: list[tuple[Card, ...]] = []

        if set_id is not None and (found := self.sets.get(set_id)) is not None:
            pools.append(found.cards)
        if expansion_id is not None and (found := self.expansions.get(expansion_id)) is not None:
            pools.append(found.cards)
        if series_id is not None and (found := self.series.get(series_id)) is not None:
            pools.append(found.cards)
        if rarity is not None:
            pools.append(self.cards_by_rarity(rarity))
        if artist is not None:
            pools.append(self.cards_by_artist(artist))
        if pokedex is not None:
            pools.append(self.cards_by_pokedex(pokedex))
        if supertype is not None:
            pools.append(self.cards_by_supertype(supertype))

        # A hierarchy filter naming something absent bounds the result to
        # nothing, which an empty pool already expresses correctly.
        if not pools:
            return self.card_list
        return min(pools, key=len)

    # ── Search ────────────────────────────────────────────────────────────────

    def search_series(
        self,
        query: str,
        /, *,
        limit: int = 25,
    ) -> tuple[Series, ...]:
        """
        Search series by name. Accent- and case-insensitive, ranked.

        Parameters
        ----------
        query : `str`
            The text to match.
        limit : `int`
            Maximum results. Defaults to 25.

        Returns
        -------
        `tuple[Series, ...]`
            Matching series, best match first.
        """
        return self.series_search.search(query, limit=limit)

    def search_expansions(
        self,
        query: str,
        /, *,
        limit: int = 25,
    ) -> tuple[Expansion, ...]:
        """
        Search expansions by name. Accent- and case-insensitive, ranked.

        Parameters
        ----------
        query : `str`
            The text to match.
        limit : `int`
            Maximum results. Defaults to 25.

        Returns
        -------
        `tuple[Expansion, ...]`
            Matching expansions, best match first.
        """
        return self.expansion_search.search(query, limit=limit)

    def search_sets(
        self,
        query: str,
        /, *,
        limit: int = 25,
    ) -> tuple[Set, ...]:
        """
        Search sets by name. Accent- and case-insensitive, ranked.

        Parameters
        ----------
        query : `str`
            The text to match.
        limit : `int`
            Maximum results. Defaults to 25.

        Returns
        -------
        `tuple[Set, ...]`
            Matching sets, best match first.
        """
        return self.set_search.search(query, limit=limit)

    def search_cards(
        self,
        query: str,
        /, *,
        limit: int = 25,
    ) -> tuple[Card, ...]:
        """
        Search cards by name. Accent- and case-insensitive, ranked.

        Parameters
        ----------
        query : `str`
            The text to match.
        limit : `int`
            Maximum results. Defaults to 25.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards, best match first.
        """
        return self.card_search.search(query, limit=limit)

    # ── Summary ───────────────────────────────────────────────────────────────

    def log_summary(self, *, warn_above_mb: float | None = None) -> None:
        """
        Log what was built — counts per level, index sizes, and size.

        Per-level sizes are not reported separately: the object graph
        cross-references itself in every direction, so measuring each
        level and summing would count shared references many times over.
        One measurement of the whole store is the only honest figure.

        Parameters
        ----------
        warn_above_mb : `float` | `None`
            Log the size at WARNING instead of INFO when it exceeds this.
            None disables the check.
        """
        levels = {
            "CATEGORIES": len(self.categories),
            "SERIES":     len(self.series),
            "EXPANSIONS": len(self.expansions),
            "SETS":       len(self.sets),
            "CARDS":      len(self.cards),
            "PRINTS":     len(self.prints),
        }
        indexes = {
            "rarity":    len(self.cards_by_rarity_index),
            "supertype": len(self.cards_by_supertype_index),
            "energy":    len(self.cards_by_energy_index),
            "subtype":   len(self.cards_by_subtype_index),
            "artist":    len(self.cards_by_artist_index),
            "pokedex":   len(self.cards_by_pokedex_index),
            "variant":   len(self.prints_by_variant_index),
        }

        width = max(len(name) for name in levels)

        LOG.debug("==== [CATALOG CACHE] ====")
        for name, count in levels.items():
            LOG.debug("[%s]%s x%d", name, " " * (width - len(name)), count)

        LOG.debug(
            "indexes: %s",
            ", ".join(f"{name} x{count}" for name, count in indexes.items()),
        )
        LOG.debug("built in %.2fms", self.build_ms)

        if self.size_mb is not None:
            exceeded = warn_above_mb is not None and self.size_mb > warn_above_mb
            level = logging.WARNING if exceeded else logging.DEBUG
            LOG.log(level, "total size: %.2fmb", self.size_mb)

        LOG.debug("=========================")
