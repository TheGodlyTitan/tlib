from __future__ import annotations
from typing import TYPE_CHECKING
from types import MappingProxyType
from time import perf_counter
from datetime import date
import logging

from database.repositories import (
    SeriesRepository,
    ExpansionRepository,
    SetRepository,
    CardRepository,
    PrintRepository,
)

from ..errors import CatalogIntegrityError

from .index import Index, SearchIndex
from .store import Catalog
from .models import (
    CardStats,
    PrintStats,
    Category,
    Series,
    Expansion,
    Set,
    Card,
    Print,
)

if TYPE_CHECKING:
    from typing import Iterable, Mapping
    from lib.enums import SeriesCategory
    from database.types import AsyncSession


__all__ = (
    "CatalogBuilder",
)


LOG = logging.getLogger(__name__)


class CatalogBuilder:
    """
    Assembles the read-only catalog from the database in one pass.

    Query strategy
    --------------
    Six queries, total — one `get_all()` per level. v1 instead walked the
    hierarchy top-down issuing a query per node: one per series for its
    expansions, one per expansion for its sets, one per set for its
    cards, one per card for its prints, plus one per set for its
    rarities. On a catalog of ~20k cards that is ~20k round trips to
    build something that fits in memory; here it is six, and the
    hierarchy is rebuilt by grouping in Python, which is where the work
    belongs.

    Linking
    -------
    The object graph contains genuine cycles — a card holds its prints,
    each print holds its card — so it cannot be built purely
    bottom-up. Objects are constructed with their graph fields defaulted,
    then wired in one pass via `object.__setattr__`.

    That bypasses `frozen=True` deliberately and is confined to `_link`.
    The alternative is dropping `frozen`, which would leave the whole
    catalog writable by any caller for the life of the process to save a
    few lines here. Immutability after construction is the guarantee that
    matters; immutability during it buys nothing.

    No business logic — construction only.

    Takes values rather than a `CatalogConfig`
    ----------------------------------------
    Built once at boot, and once more per admin rebuild, and never
    re-read in between. Defaults match `CatalogConfig`'s own, so an
    unpacked call and a validated section agree on what "not specified"
    means.

    Parameters
    ----------
    session : `AsyncSession`
        The session every repository read goes through.
    warn_above_mb : `float` | `None`
        How large the catalog may measure before a warning. Pass `None`
        to never warn. Only consulted when `measure_size` is on.
    measure_size : `bool`
        Whether the built catalog's memory footprint is measured.
    check_integrity : `bool`
        Whether the assembled graph is validated.
    strict : `bool`
        Whether a failed integrity check raises rather than logging.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        warn_above_mb:   float | None = None,
        measure_size:    bool = True,
        check_integrity: bool = True,
        strict:          bool = True,
    ) -> None:
        self._warn_above_mb   = warn_above_mb
        self._measure_size    = measure_size
        self._check_integrity = check_integrity
        self._strict          = strict

        self._series_repo    = SeriesRepository(session)
        self._expansion_repo = ExpansionRepository(session)
        self._set_repo       = SetRepository(session)
        self._card_repo      = CardRepository(session)
        self._print_repo     = PrintRepository(session)

    # ── Entry Point ───────────────────────────────────────────────────────────

    async def build(self) -> Catalog:
        """
        Read the catalog and return the assembled read-only store.

        Returns
        -------
        `Catalog`
            The built store.

        Raises
        ------
        `CatalogIntegrityError`
            If validation is enabled and strict, and the assembled graph
            fails a check.
        """
        start = perf_counter()

        rows = await self._load()
        self._remember(rows)

        prints     = self._build_prints(rows["prints"])
        cards      = self._build_cards(rows["cards"], rows["pokedex"])
        sets       = self._build_sets(rows["sets"], rows["rarities"])
        expansions = self._build_expansions(rows["expansions"])
        series     = self._build_series(rows["series"])
        categories: dict[SeriesCategory, Category] = {}

        self._link(categories, series, expansions, sets, cards, prints)

        if self._check_integrity:
            problems = self._validate(
                categories, series, expansions, sets, cards, prints
            )
            if problems:
                self._report(problems)

        build_ms = (perf_counter() - start) * 1000
        store = self._assemble(
            categories, series, expansions, sets, cards, prints, build_ms
        )

        store.log_summary(warn_above_mb=self._warn_above_mb)

        return store

    # ── Load ──────────────────────────────────────────────────────────────────

    async def _load(self) -> dict[str, list]:
        """
        Fetch every catalog row in six bulk queries.

        Returns
        -------
        `dict[str, list]`
            Raw ORM rows keyed by level, plus the two child collections
            (`rarities`, `pokedex`) that hang off sets and cards.
        """
        series     = await self._series_repo.get_all()
        expansions = await self._expansion_repo.get_all()
        sets       = await self._set_repo.get_all()
        prints     = await self._print_repo.get_all()
        rarities   = await self._set_repo.get_all_rarities()

        # Pokedex numbers have no bulk accessor of their own, so they are
        # eagerly loaded alongside the cards. `load=` is not optional
        # here: touching a lazy relation outside a greenlet raises
        # MissingGreenlet under asyncio, so a missing eager load fails
        # loudly rather than silently issuing a query per card.
        cards = await self._card_repo.get_all(load=["pokedex"])
        pokedex = [
            (card.id, entry.number)
            for card in cards
            for entry in card.pokedex
        ]

        return {
            "series":     series,
            "expansions": expansions,
            "sets":       sets,
            "cards":      cards,
            "prints":     prints,
            "rarities":   rarities,
            "pokedex":    pokedex,
        }

    # ── Construct ─────────────────────────────────────────────────────────────

    def _build_prints(self, rows: Iterable) -> dict[str, Print]:
        """
        Build every print, unwired.

        Parameters
        ----------
        rows : `Iterable`
            `PrintRow` ORM rows.

        Returns
        -------
        `dict[str, Print]`
            Prints by ID.
        """
        return {
            row.id: Print(
                id        = row.id,
                variant   = row.variant,
                chance    = row.chance,
                flags     = row.flags,
                image_url = row.image_url,
            )
            for row in rows
        }

    def _build_cards(
        self,
        rows:    Iterable,
        pokedex: Iterable[tuple[str, int]],
    ) -> dict[str, Card]:
        """
        Build every card, unwired, with its Pokedex numbers attached.

        Parameters
        ----------
        rows : `Iterable`
            `CardRow` ORM rows.
        pokedex : `Iterable[tuple[str, int]]`
            (card id, number) pairs.

        Returns
        -------
        `dict[str, Card]`
            Cards by ID.
        """
        numbers: dict[str, list[int]] = {}
        for card_id, number in pokedex:
            numbers.setdefault(card_id, []).append(number)

        return {
            row.id: Card(
                id        = row.id,
                name      = row.name,
                number    = row.number,
                rarity    = row.rarity,
                supertype = row.supertype,
                subtypes  = row.subtypes,
                energy    = row.energy,
                is_secret = row.is_secret,
                weight    = row.weight,
                image_url = row.image_url,
                artist    = row.artist,
                pokedex   = tuple(sorted(numbers.get(row.id, ()))),
            )
            for row in rows
        }

    def _build_sets(
        self,
        rows:     Iterable,
        rarities: Iterable,
    ) -> dict[str, Set]:
        """
        Build every set, unwired, with its rarity chances attached.

        Parameters
        ----------
        rows : `Iterable`
            `SetRow` ORM rows.
        rarities : `Iterable`
            `SetRarity` ORM rows, across every set.

        Returns
        -------
        `dict[str, Set]`
            Sets by ID.
        """
        chances: dict[str, dict] = {}
        for rarity in rarities:
            chances.setdefault(rarity.set_id, {})[rarity.rarity] = rarity.chance

        return {
            row.id: Set(
                id            = row.id,
                name          = row.name,
                is_subset     = row.is_subset,
                printed_total = row.printed_total,
                weight        = row.weight,
                rarities      = MappingProxyType(chances.get(row.id, {})),
            )
            for row in rows
        }

    def _build_expansions(self, rows: Iterable) -> dict[str, Expansion]:
        """
        Build every expansion, unwired.

        Parameters
        ----------
        rows : `Iterable`
            `ExpansionRow` ORM rows.

        Returns
        -------
        `dict[str, Expansion]`
            Expansions by ID.
        """
        return {
            row.id: Expansion(
                id           = row.id,
                name         = row.name,
                code         = row.code,
                type         = row.type,
                release_date = row.release_date,
                weight       = row.weight,
                symbol_url   = row.symbol_url,
                logo_url     = row.logo_url,
            )
            for row in rows
        }

    def _build_series(self, rows: Iterable) -> dict[str, Series]:
        """
        Build every series, unwired.

        Parameters
        ----------
        rows : `Iterable`
            `SeriesRow` ORM rows.

        Returns
        -------
        `dict[str, Series]`
            Series by ID.
        """
        return {
            row.id: Series(
                id           = row.id,
                name         = row.name,
                era          = row.era,
                release_date = row.release_date,
                weight       = row.weight,
                image_url    = row.image_url,
            )
            for row in rows
        }

    # ── Link ──────────────────────────────────────────────────────────────────

    def _link(
        self,
        categories: dict[SeriesCategory, Category],
        series:     dict[str, Series],
        expansions: dict[str, Expansion],
        sets:       dict[str, Set],
        cards:      dict[str, Card],
        prints:     dict[str, Print],
    ) -> None:
        """
        Wire the object graph bottom-up and flatten descendants downward.

        Uses `object.__setattr__` to populate fields on frozen instances.
        See the class docstring for why that trade is the right one.

        Parameters
        ----------
        categories : `dict[SeriesCategory, Category]`
            Populated in place — the categories are discovered here.
        series, expansions, sets, cards, prints
            The unwired objects, keyed by ID.
        """
        set_attr = object.__setattr__

        # Prints -> cards, and cards <- prints.
        by_card: dict[str, list[Print]] = {}
        for print_ in prints.values():
            card = cards.get(self._print_card[print_.id])
            if card is None:
                continue  # orphan; reported by _validate
            set_attr(print_, "card", card)
            by_card.setdefault(card.id, []).append(print_)

        for card in cards.values():
            owned = by_card.get(card.id, [])
            owned.sort(key=lambda p: p.chance, reverse=True)
            set_attr(card, "prints", tuple(owned))

        # Cards -> sets, and sets <- cards.
        by_set: dict[str, list[Card]] = {}
        for card in cards.values():
            parent = sets.get(self._card_set[card.id])
            if parent is None:
                continue
            set_attr(card, "set", parent)
            by_set.setdefault(parent.id, []).append(card)

        for set_ in sets.values():
            owned = by_set.get(set_.id, [])
            owned.sort(key=_collector_order)
            self._fill(set_, cards=tuple(owned))

        # Sets -> expansions.
        by_expansion: dict[str, list[Set]] = {}
        for set_ in sets.values():
            parent = expansions.get(self._set_expansion[set_.id])
            if parent is None:
                continue
            set_attr(set_, "expansion", parent)
            by_expansion.setdefault(parent.id, []).append(set_)

        for expansion in expansions.values():
            owned = by_expansion.get(expansion.id, [])
            # Primary set first, then subsets — the order every caller
            # rendering an expansion wants.
            owned.sort(key=lambda s: (s.is_subset, s.name))
            set_attr(expansion, "sets", tuple(owned))
            self._fill(
                expansion,
                cards=tuple(c for s in owned for c in s.cards),
            )

        # Expansions -> series.
        by_series: dict[str, list[Expansion]] = {}
        for expansion in expansions.values():
            parent = series.get(self._expansion_series[expansion.id])
            if parent is None:
                continue
            set_attr(expansion, "series", parent)
            by_series.setdefault(parent.id, []).append(expansion)

        for one in series.values():
            owned = by_series.get(one.id, [])
            owned.sort(key=lambda e: (e.release_date, e.id))
            set_attr(one, "expansions", tuple(owned))
            set_attr(one, "sets", tuple(s for e in owned for s in e.sets))
            self._fill(one, cards=tuple(c for e in owned for c in e.cards))

        # Series -> categories. Discovered rather than declared.
        by_category: dict[SeriesCategory, list[Series]] = {}
        for one in series.values():
            by_category.setdefault(self._series_category[one.id], []).append(one)

        for category_type, owned in by_category.items():
            owned.sort(key=lambda s: (s.release_date, s.id))
            category = Category(type=category_type)
            set_attr(category, "series", tuple(owned))
            set_attr(category, "expansions",
                     tuple(e for s in owned for e in s.expansions))
            set_attr(category, "sets", tuple(s for x in owned for s in x.sets))
            self._fill(category, cards=tuple(c for s in owned for c in s.cards))

            for one in owned:
                set_attr(one, "category", category)

            categories[category_type] = category

    def _fill(self, container, *, cards: tuple[Card, ...]) -> None:
        """
        Populate a container's cards, flattened prints, and both stat
        blocks.

        Every container needs the same four fields derived from the same
        card tuple, so deriving them in one place is what keeps the four
        levels from drifting the way v1's copies did.

        Parameters
        ----------
        container
            The `CardCollection` to fill.
        cards : `tuple[Card, ...]`
            Every card at or below this container.
        """
        prints = tuple(p for c in cards for p in c.prints)
        object.__setattr__(container, "cards", cards)
        object.__setattr__(container, "prints", prints)
        object.__setattr__(container, "card_stats", CardStats.of(cards))
        object.__setattr__(container, "print_stats", PrintStats.of(prints))

    # ── Validate ──────────────────────────────────────────────────────────────

    def _validate(
        self,
        categories: Mapping,
        series:     Mapping,
        expansions: Mapping,
        sets:       Mapping,
        cards:      Mapping,
        prints:     Mapping,
    ) -> tuple[str, ...]:
        """
        Check the assembled graph for problems worth failing over.

        The cache is built once and trusted for the process lifetime, so
        a broken edge found here is far cheaper than the same breakage
        surfacing as an `AttributeError` inside a command handler later.
        Every problem is collected rather than raising on the first — a
        catalog with one orphan usually has several, and an author fixing
        them wants the whole list.

        Returns
        -------
        `tuple[str, ...]`
            One line per problem. Empty when the graph is sound.
        """
        problems: list[str] = []

        for print_ in prints.values():
            if print_.card is None:
                problems.append(
                    f"print {print_.id!r} references unknown card "
                    f"{self._print_card[print_.id]!r}"
                )
        for card in cards.values():
            if card.set is None:
                problems.append(
                    f"card {card.id!r} references unknown set "
                    f"{self._card_set[card.id]!r}"
                )
            elif not card.prints:
                problems.append(f"card {card.id!r} has no prints")
            elif card.primary_print is None:
                problems.append(
                    f"card {card.id!r} has {len(card.prints)} print(s) but no "
                    f"primary — every print carries a variant label"
                )
        for set_ in sets.values():
            if set_.expansion is None:
                problems.append(
                    f"set {set_.id!r} references unknown expansion "
                    f"{self._set_expansion[set_.id]!r}"
                )
            else:
                unconfigured = set_.rarities_present - set_.configured_rarities
                if unconfigured:
                    listed = ", ".join(sorted(r.value for r in unconfigured))
                    problems.append(
                        f"set {set_.id!r} has cards at unconfigured "
                        f"rarities: {listed}"
                    )
        for expansion in expansions.values():
            if expansion.series is None:
                problems.append(
                    f"expansion {expansion.id!r} references unknown series "
                    f"{self._expansion_series[expansion.id]!r}"
                )
            elif expansion.primary_set is None and expansion.sets:
                problems.append(
                    f"expansion {expansion.id!r} has "
                    f"{len(expansion.sets)} set(s) but no primary — every one "
                    f"is flagged is_subset"
                )
        for one in series.values():
            if one.category is None:
                problems.append(f"series {one.id!r} was not assigned a category")

        return tuple(problems)

    def _report(self, problems: tuple[str, ...]) -> None:
        """
        Raise or log the integrity problems, per configuration.

        Parameters
        ----------
        problems : `tuple[str, ...]`
            The problems found.

        Raises
        ------
        `CatalogIntegrityError`
            When `config.strict` is set.
        """
        if self._strict:
            raise CatalogIntegrityError(problems)

        LOG.warning("Catalog failed %d integrity check(s):", len(problems))
        for problem in problems:
            LOG.warning("  - %s", problem)

    # ── Assemble ──────────────────────────────────────────────────────────────

    def _assemble(
        self,
        categories: dict,
        series:     dict,
        expansions: dict,
        sets:       dict,
        cards:      dict,
        prints:     dict,
        build_ms:   float,
    ) -> Catalog:
        """
        Build the indexes and wrap everything in the read-only store.

        Parameters
        ----------
        categories, series, expansions, sets, cards, prints
            The wired objects, keyed by ID.
        build_ms : `float`
            Elapsed build time so far, in milliseconds.

        Returns
        -------
        `Catalog`
            The finished store.
        """
        card_values  = tuple(cards.values())
        print_values = tuple(prints.values())

        store = Catalog(
            categories = MappingProxyType(dict(categories)),
            series     = MappingProxyType(dict(series)),
            expansions = MappingProxyType(dict(expansions)),
            sets       = MappingProxyType(dict(sets)),
            cards      = MappingProxyType(dict(cards)),
            prints     = MappingProxyType(dict(prints)),

            cards_by_rarity_index    = Index.build(card_values, lambda c: c.rarity),
            cards_by_supertype_index = Index.build(card_values, lambda c: c.supertype),
            cards_by_energy_index    = Index.build_multi(card_values, lambda c: c.energy),
            cards_by_subtype_index   = Index.build_multi(card_values, lambda c: c.subtypes),
            cards_by_artist_index    = Index.build(card_values, lambda c: c.artist),
            cards_by_pokedex_index   = Index.build_multi(card_values, lambda c: c.pokedex),
            prints_by_variant_index  = Index.build(print_values, lambda p: p.variant),

            series_search    = SearchIndex.build(series.values(),     lambda s: s.name),
            expansion_search = SearchIndex.build(expansions.values(), lambda e: e.name),
            set_search       = SearchIndex.build(sets.values(),       lambda s: s.name),
            card_search      = SearchIndex.build(card_values,         lambda c: c.name),

            built_at    = date.today(),
            build_ms    = build_ms,
            card_stats  = CardStats.of(card_values),
            print_stats = PrintStats.of(print_values),
        )

        if self._measure_size:
            object.__setattr__(store, "size_mb", _measure(store))

        return store

    # ── Raw Foreign Keys ──────────────────────────────────────────────────────
    #
    # The cached objects hold object references, not foreign keys, so the
    # keys have to live somewhere until linking is done. Keeping them in
    # builder-local maps — rather than as fields on the cached objects the
    # way v1 did — is what lets the models carry a single source of truth
    # for parentage.
    #
    # One map per edge, not one keyspace for everything: a primary print's
    # ID *equals* its card's ID by design, so a single ID-keyed map has
    # every card silently overwriting its own primary print.

    _print_card:      dict[str, str]
    _card_set:        dict[str, str]
    _set_expansion:   dict[str, str]
    _expansion_series: dict[str, str]
    _series_category: dict[str, SeriesCategory]

    def _remember(self, rows: dict[str, list]) -> None:
        """
        Record every row's foreign keys for the linking pass.

        Parameters
        ----------
        rows : `dict[str, list]`
            The raw ORM rows, as returned by `_load`.
        """
        self._print_card       = {r.id: r.card_id for r in rows["prints"]}
        self._card_set         = {r.id: r.set_id for r in rows["cards"]}
        self._set_expansion    = {r.id: r.expansion_id for r in rows["sets"]}
        self._expansion_series = {r.id: r.series_id for r in rows["expansions"]}
        self._series_category  = {r.id: r.category for r in rows["series"]}


def _collector_order(card: Card) -> tuple[int, int, str]:
    """
    Sort key placing cards in collector order.

    Numeric collector numbers sort numerically — ``"2"`` before ``"10"``,
    which a plain string sort gets wrong — and non-numeric ones
    (``"SV49"``, ``"TG12"``) sort after them, alphabetically.

    Parameters
    ----------
    card : `Card`
        The card to key.

    Returns
    -------
    `tuple[int, int, str]`
        (is non-numeric, numeric value, raw number).
    """
    number = card.number
    if number.isdigit():
        return (0, int(number), number)
    return (1, 0, number)


def _measure(store: Catalog) -> float | None:
    """
    Measure a store's in-memory footprint in megabytes.

    Returns
    -------
    `float` | `None`
        The size, or None if pympler is unavailable.
    """
    try:
        from pympler import asizeof
    except ImportError:
        LOG.debug("pympler not installed — skipping cache size measurement")
        return None
    return asizeof.asizeof(store) / (1024 * 1024)
