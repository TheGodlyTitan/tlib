from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy.orm import selectinload
from sqlalchemy import select

from database.models import (
    PokedexNumber,
    ExpansionRow,
    CardRow,
    SetRow,
)
from ..repository import (
    SoftDeleteRepository,
    OwnedRowsRepository,
    SearchableRepository,
)

if TYPE_CHECKING:
    from typing import Iterable
    from sqlalchemy import ColumnExpressionArgument
    from lib.types import (
        ExpansionID,
        SeriesID,
        CardID,
        SetID,
    )
    from lib.enums import (
        CardSupertype,
        CardSubtypes,
        CardEnergy,
        CardRarity,
    )
    from database.types import (
        CardRelation,
        RelationMap,
    )


class CardRepository(
    SoftDeleteRepository[CardRow, "CardID"],
    OwnedRowsRepository[CardRow, "CardID", PokedexNumber],
    SearchableRepository[CardRow],
):
    """
    Data access layer for CardRow models, and for the PokedexNumber rows
    they own.

    Cards are written by the sync pipeline via direct session upserts;
    the write methods here exist for admin tooling and tests. Most
    catalog lookups at runtime are served by Catalog.

    Pokédex numbers have no existence apart from their card, so they are
    never addressed on their own — `create` and `update` take them
    alongside the card's own columns, and a hard delete takes them with
    it. The mechanics of that come from `OwnedRowsRepository`; this class
    supplies only the row shape and the domain keyword.

    Secrecy
    -------
    Every read takes a tri-state `secret` argument: True for secret
    rares only, False for ordinary cards only, None (the default) for
    both. It is a per-call filter rather than part of `_scope()`, since
    unlike soft deletion a secret card is not hidden — just distinguished.

    Hierarchy
    ---------
    A card knows only its set, so reads scoped to an expansion or a
    series resolve through subqueries over the levels between — see
    `_in_expansion` and `_in_series`. A subquery rather than a join
    because every read and count here spreads its clauses into the shared
    primitives, and a join would need `distinct=True` threaded through
    each of them to stay correct.

    No business logic — raw data access only.
    """

    MODEL: ClassVar[type[CardRow]] = CardRow

    ENTITY:        ClassVar[str] = "card"
    RESTRICTED_BY: ClassVar[str] = "prints"

    CHILD:     ClassVar[type[PokedexNumber]] = PokedexNumber
    CHILD_KEY: ClassVar[str] = "card_id"

    # Ordered by ID, which is "{expansion}-{number}" — so cards group by
    # expansion, and every read has a deterministic order. That matters
    # for more than tidiness: `LIMIT`/`OFFSET` over an unordered select
    # can repeat a row on one page and skip it on the next, which is
    # exactly what paging through a filtered find would do.
    ORDER_BY: ClassVar[tuple[str, ...]] = ("id",)

    # search_cards matches names only. CardRow.id is the composite
    # "{expansion}-{number}" — searching it would match collector
    # numbers, not cards.
    SEARCH_FIELDS: ClassVar[tuple[str, ...]] = ("name",)

    RELATIONS: ClassVar[RelationMap] = {
        "prints":  lambda: selectinload(CardRow.prints),
        "pokedex": lambda: selectinload(CardRow.pokedex),
        "set":     lambda: selectinload(CardRow.set),
    }

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _secret(
        self,
        secret: bool | None,
    ) -> tuple[ColumnExpressionArgument[bool], ...]:
        """
        Render the tri-state `secret` argument as filter clauses.

        Parameters
        ----------
        secret : `bool` | `None`
            True for secret cards, False for ordinary ones, None for no
            filter at all.

        Returns
        -------
        `tuple[ColumnExpressionArgument[bool], ...]`
            One clause, or none when `secret` is None.
        """
        return self._is(CardRow.is_secret, secret)

    def _in_expansion(
        self,
        expansion_id: ExpansionID | None,
    ) -> tuple[ColumnExpressionArgument[bool], ...]:
        """
        Render an optional expansion filter as clauses.

        Parameters
        ----------
        expansion_id : `ExpansionID` | `None`
            The expansion to scope to. None applies no filter.

        Returns
        -------
        `tuple[ColumnExpressionArgument[bool], ...]`
            One clause matching cards in any of that expansion's sets, or
            none when `expansion_id` is None.
        """
        if expansion_id is None:
            return ()
        return (
            CardRow.set_id.in_(
                select(SetRow.id)
                .where(SetRow.expansion_id == expansion_id)
            ),
        )

    def _in_series(
        self,
        series_id: SeriesID | None,
    ) -> tuple[ColumnExpressionArgument[bool], ...]:
        """
        Render an optional series filter as clauses.

        Parameters
        ----------
        series_id : `SeriesID` | `None`
            The series to scope to. None applies no filter.

        Returns
        -------
        `tuple[ColumnExpressionArgument[bool], ...]`
            One clause matching cards anywhere under that series, or none
            when `series_id` is None.
        """
        if series_id is None:
            return ()
        return (
            CardRow.set_id.in_(
                select(SetRow.id)
                .where(
                    SetRow.expansion_id.in_(
                        select(ExpansionRow.id)
                        .where(ExpansionRow.series_id == series_id)
                    )
                )
            ),
        )

    def _child_rows(
        self,
        parent_id: CardID,
        payload:   list[int],
        /,
    ) -> Iterable[PokedexNumber]:
        """
        Build a card's PokedexNumber rows.

        Parameters
        ----------
        parent_id : `CardID`
            The card these numbers belong to.
        payload : `list[int]`
            The Pokédex numbers.

        Returns
        -------
        `Iterable[PokedexNumber]`
            The rows to insert.
        """
        return [
            PokedexNumber(card_id=parent_id, number=number)
            for number in payload
        ]

    # ── Create ────────────────────────────────────────────────────────────────

    async def create(
        self,
        *,
        pokedex: list[int] | None = None,
        **fields,
    ) -> CardRow:
        """
        Insert a new card, along with any Pokédex numbers given.

        Parameters
        ----------
        pokedex : `list[int]` | `None`
            Pokédex numbers for this card. None and an empty list both
            mean "no numbers".
        **fields
            Column values for the new card.

        Returns
        -------
        `CardRow`
            The newly created row.
        """
        row = await super().create(**fields)
        if pokedex:
            self._add_owned(row.id, pokedex)
            await self.session.flush()
        return row

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_all(
        self,
        *,
        secret: bool | None = None,
        load:   list[CardRelation] | None = None,
        limit:  int | None = None,
        offset: int | None = None,
    ) -> list[CardRow]:
        """
        Return every visible card.

        Parameters
        ----------
        secret : `bool` | `None`
            Filter by secret status. None applies no filter.
        load : `list[CardRelation]` | `None`
            Relations to eagerly load.
        limit : `int` | `None`
            Maximum cards to return. None means every match.
        offset : `int` | `None`
            Cards to skip first, for paging.

        Returns
        -------
        `list[CardRow]`
            Matching cards, or an empty list.
        """
        return await self._fetch_where(
            *self._secret(secret),
            load   = load,
            limit  = limit,
            offset = offset,
        )

    async def get_by_set(
        self,
        set_id: SetID,
        /, *,
        secret: bool | None = None,
        load:   list[CardRelation] | None = None,
        limit:  int | None = None,
        offset: int | None = None,
    ) -> list[CardRow]:
        """
        Return every card belonging to the given set.

        Parameters
        ----------
        set_id : `SetID`
            The parent set.
        secret : `bool` | `None`
            Filter by secret status.
        load : `list[CardRelation]` | `None`
            Relations to eagerly load.
        limit : `int` | `None`
            Maximum cards to return. None means every match.
        offset : `int` | `None`
            Cards to skip first, for paging.

        Returns
        -------
        `list[CardRow]`
            Matching cards, or an empty list.
        """
        return await self._fetch_where(
            CardRow.set_id == set_id,
            *self._secret(secret),
            load   = load,
            limit  = limit,
            offset = offset,
        )

    async def get_by_expansion(
        self,
        expansion_id: ExpansionID,
        /, *,
        secret:       bool | None = None,
        load:         list[CardRelation] | None = None,
        limit:        int | None = None,
        offset:       int | None = None,
    ) -> list[CardRow]:
        """
        Return every card in any of an expansion's sets.

        The read the catalog's deep queries are built on: cards belong to
        sets, but users think in expansions, so the level between is
        resolved here rather than by the caller gathering set IDs first
        and issuing a query per set.

        Parameters
        ----------
        expansion_id : `ExpansionID`
            The parent expansion.
        secret : `bool` | `None`
            Filter by secret status.
        load : `list[CardRelation]` | `None`
            Relations to eagerly load.
        limit : `int` | `None`
            Maximum cards to return. None means every match.
        offset : `int` | `None`
            Cards to skip first, for paging.

        Returns
        -------
        `list[CardRow]`
            Matching cards, or an empty list.
        """
        return await self._fetch_where(
            *self._in_expansion(expansion_id),
            *self._secret(secret),
            load   = load,
            limit  = limit,
            offset = offset,
        )

    async def get_by_series(
        self,
        series_id: SeriesID,
        /, *,
        secret:    bool | None = None,
        load:      list[CardRelation] | None = None,
        limit:     int | None = None,
        offset:    int | None = None,
    ) -> list[CardRow]:
        """
        Return every card anywhere under a series.

        Parameters
        ----------
        series_id : `SeriesID`
            The parent series.
        secret : `bool` | `None`
            Filter by secret status.
        load : `list[CardRelation]` | `None`
            Relations to eagerly load.
        limit : `int` | `None`
            Maximum cards to return. None means every match.
        offset : `int` | `None`
            Cards to skip first, for paging.

        Returns
        -------
        `list[CardRow]`
            Matching cards, or an empty list.
        """
        return await self._fetch_where(
            *self._in_series(series_id),
            *self._secret(secret),
            load   = load,
            limit  = limit,
            offset = offset,
        )

    async def get_by_supertype(
        self,
        supertype: CardSupertype,
        /, *,
        secret:    bool | None = None,
        load:      list[CardRelation] | None = None,
    ) -> list[CardRow]:
        """
        Return every card of the given supertype.

        Parameters
        ----------
        supertype : `CardSupertype`
            The supertype to filter by.
        secret : `bool` | `None`
            Filter by secret status.
        load : `list[CardRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[CardRow]`
            Matching cards, or an empty list.
        """
        return await self._fetch_where(
            CardRow.supertype == supertype, *self._secret(secret), load=load
        )

    async def get_by_subtype(
        self,
        subtype: CardSubtypes,
        /, *,
        secret:  bool | None = None,
        load:    list[CardRelation] | None = None,
    ) -> list[CardRow]:
        """
        Return every card sharing at least one subtype bit with
        `subtype`.

        Parameters
        ----------
        subtype : `CardSubtypes`
            The bitmask to test against. `CardSubtypes.NONE` is zero and
            therefore matches nothing.
        secret : `bool` | `None`
            Filter by secret status.
        load : `list[CardRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[CardRow]`
            Matching cards, or an empty list.
        """
        return await self._fetch_where(
            CardRow.subtypes.op("&")(subtype) != 0,
            *self._secret(secret),
            load=load,
        )

    async def get_by_energy(
        self,
        energy: CardEnergy,
        /, *,
        secret: bool | None = None,
        load:   list[CardRelation] | None = None,
    ) -> list[CardRow]:
        """
        Return every card sharing at least one energy bit with `energy`.

        Parameters
        ----------
        energy : `CardEnergy`
            The bitmask to test against. `CardEnergy.NONE` is zero and
            therefore matches nothing.
        secret : `bool` | `None`
            Filter by secret status.
        load : `list[CardRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[CardRow]`
            Matching cards, or an empty list.
        """
        return await self._fetch_where(
            CardRow.energy.op("&")(energy) != 0,
            *self._secret(secret),
            load=load,
        )

    async def get_by_rarity(
        self,
        rarity: CardRarity,
        /, *,
        secret: bool | None = None,
        load:   list[CardRelation] | None = None,
    ) -> list[CardRow]:
        """
        Return every card of the given rarity.

        Parameters
        ----------
        rarity : `CardRarity`
            The rarity to filter by.
        secret : `bool` | `None`
            Filter by secret status.
        load : `list[CardRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[CardRow]`
            Matching cards, or an empty list.
        """
        return await self._fetch_where(
            CardRow.rarity == rarity, *self._secret(secret), load=load
        )

    async def get_by_artist(
        self,
        artist: str,
        /, *,
        secret: bool | None = None,
        load:   list[CardRelation] | None = None,
    ) -> list[CardRow]:
        """
        Return every card by the given artist. Exact match, not partial.

        Parameters
        ----------
        artist : `str`
            The artist name to filter by.
        secret : `bool` | `None`
            Filter by secret status.
        load : `list[CardRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[CardRow]`
            Matching cards, or an empty list.
        """
        return await self._fetch_where(
            CardRow.artist == artist, *self._secret(secret), load=load
        )

    async def get_by_pokedex(
        self,
        pokedex: int,
        /, *,
        secret:  bool | None = None,
        load:    list[CardRelation] | None = None,
    ) -> list[CardRow]:
        """
        Return every card carrying the given Pokédex number.

        Distinct: a card with several Pokédex numbers is returned once,
        not once per number.

        Parameters
        ----------
        pokedex : `int`
            The Pokédex number to filter by.
        secret : `bool` | `None`
            Filter by secret status.
        load : `list[CardRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[CardRow]`
            Matching cards, or an empty list.
        """
        return await self._fetch_all(
            self._select()
            .join(CardRow.pokedex)
            .where(PokedexNumber.number == pokedex, *self._secret(secret))
            .options(*self._load_options(load))
            .distinct()
        )

    # ── Update ────────────────────────────────────────────────────────────────

    async def update(
        self,
        id: CardID,
        /, *,
        pokedex: list[int] | None = None,
        **fields,
    ) -> CardRow | None:
        """
        Update a card's columns, and replace its Pokédex numbers if
        given.

        Parameters
        ----------
        id : `CardID`
            The ID of the card to update.
        pokedex : `list[int]` | `None`
            Replacement Pokédex numbers. None leaves the existing ones
            alone; an empty list clears them.
        **fields
            Column values to set.

        Returns
        -------
        `CardRow` | `None`
            The updated row, or None if no visible card has that ID.
        """
        row = await super().update(id, **fields)
        if row is None:
            return None

        if pokedex is not None:
            await self._replace_owned(id, pokedex)
            await self.session.flush()

        return row

    # ── Counts ────────────────────────────────────────────────────────────────

    async def count(self, *, secret: bool | None = None) -> int:
        """
        Return the number of visible cards.

        Parameters
        ----------
        secret : `bool` | `None`
            Filter by secret status. None counts both.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(*self._secret(secret))

    async def count_by_expansion(self, expansion_id: ExpansionID, /) -> int:
        """
        Return the number of cards across an expansion's sets.

        Parameters
        ----------
        expansion_id : `ExpansionID`
            The parent expansion.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(*self._in_expansion(expansion_id))

    async def count_by_series(self, series_id: SeriesID, /) -> int:
        """
        Return the number of cards anywhere under a series.

        Parameters
        ----------
        series_id : `SeriesID`
            The parent series.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(*self._in_series(series_id))

    async def count_by_set(self, set_id: SetID, /) -> int:
        """
        Return the number of cards in the given set.

        Parameters
        ----------
        set_id : `SetID`
            The parent set.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(CardRow.set_id == set_id)

    async def count_by_supertype(self, supertype: CardSupertype, /) -> int:
        """
        Return the number of cards of the given supertype.

        Parameters
        ----------
        supertype : `CardSupertype`
            The supertype to filter by.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(CardRow.supertype == supertype)

    async def count_by_subtype(self, subtype: CardSubtypes, /) -> int:
        """
        Return the number of cards sharing a subtype bit with `subtype`.

        Parameters
        ----------
        subtype : `CardSubtypes`
            The bitmask to test against.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(CardRow.subtypes.op("&")(subtype) != 0)

    async def count_by_energy(self, energy: CardEnergy, /) -> int:
        """
        Return the number of cards sharing an energy bit with `energy`.

        Parameters
        ----------
        energy : `CardEnergy`
            The bitmask to test against.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(CardRow.energy.op("&")(energy) != 0)

    async def count_by_rarity(self, rarity: CardRarity, /) -> int:
        """
        Return the number of cards of the given rarity.

        Parameters
        ----------
        rarity : `CardRarity`
            The rarity to filter by.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(CardRow.rarity == rarity)

    async def count_by_artist(self, artist: str, /) -> int:
        """
        Return the number of cards by the given artist.

        Parameters
        ----------
        artist : `str`
            The artist name to filter by.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(CardRow.artist == artist)

    async def count_by_pokedex(self, pokedex: int, /) -> int:
        """
        Return the number of cards carrying the given Pokédex number.

        Counts each card once, even when it has several numbers.

        Parameters
        ----------
        pokedex : `int`
            The Pokédex number to filter by.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(
            PokedexNumber.number == pokedex,
            joins=(CardRow.pokedex,),
            distinct=True,
        )

    # ── Find ──────────────────────────────────────────────────────────────────

    def _filters(
        self,
        *,
        name:         str | None = None,
        set_id:       SetID | None = None,
        expansion_id: ExpansionID | None = None,
        series_id:    SeriesID | None = None,
        supertype:    CardSupertype | None = None,
        rarity:       CardRarity | None = None,
        energy:       CardEnergy | None = None,
        subtypes:     CardSubtypes | None = None,
        artist:       str | None = None,
        number:       str | None = None,
        pokedex:      int | None = None,
        secret:       bool | None = None,
    ) -> tuple[ColumnExpressionArgument[bool], ...]:
        """
        Render a whole filter set as clauses, skipping the ones not given.

        One place that knows how each dimension is matched — equality for
        the scalars, overlap for the bitmasks, a case-insensitive
        substring for the name — so `find` and `count_matching` cannot
        disagree about what a filter means. Every argument is optional and
        None means "not filtered", so a caller passes whatever the user
        actually chose.

        Parameters
        ----------
        name : `str` | `None`
            Case-insensitive substring of the card's name.
        set_id, expansion_id, series_id
            Restrict to one point in the hierarchy. Combining them is
            allowed and simply narrows further.
        supertype : `CardSupertype` | `None`
            Restrict to one supertype.
        rarity : `CardRarity` | `None`
            Restrict to one rarity.
        energy : `CardEnergy` | `None`
            Restrict to cards sharing at least one energy type.
        subtypes : `CardSubtypes` | `None`
            Restrict to cards sharing at least one subtype.
        artist : `str` | `None`
            Restrict to this artist, matched exactly.
        number : `str` | `None`
            Restrict to this exact collector number.
        pokedex : `int` | `None`
            Restrict to cards featuring this Pokédex number.
        secret : `bool` | `None`
            Filter by secret status.

        Returns
        -------
        `tuple[ColumnExpressionArgument[bool], ...]`
            The clauses, to be AND'd on top of `_scope()`.
        """
        clauses: tuple[ColumnExpressionArgument[bool], ...] = (
            *self._in_expansion(expansion_id),
            *self._in_series(series_id),
            *self._eq(CardRow.set_id, set_id),
            *self._eq(CardRow.supertype, supertype),
            *self._eq(CardRow.rarity, rarity),
            *self._eq(CardRow.artist, artist),
            *self._eq(CardRow.number, number),
            *self._overlaps(CardRow.energy, energy),
            *self._overlaps(CardRow.subtypes, subtypes),
            *self._secret(secret),
        )
        if name:
            clauses = (*clauses, CardRow.name.ilike(f"%{name}%"))
        if pokedex is not None:
            # A subquery rather than a join: a card with several Pokédex
            # numbers would otherwise appear once per number, and every
            # caller of `_filters` would have to remember `distinct`.
            clauses = (
                *clauses,
                CardRow.id.in_(
                    select(PokedexNumber.card_id)
                    .where(PokedexNumber.number == pokedex)
                ),
            )
        return clauses

    async def find(
        self,
        *,
        load:   list[CardRelation] | None = None,
        limit:  int | None = None,
        offset: int | None = None,
        **filters,
    ) -> list[CardRow]:
        """
        Return cards matching every filter given, AND'd together.

        The one read that answers an arbitrary combination of dimensions,
        rather than one `get_by_*` per dimension. Paged, because a filter
        set this open-ended can legitimately match thousands of cards and
        the caller is usually showing one screen of them.

        Parameters
        ----------
        load : `list[CardRelation]` | `None`
            Relations to eagerly load.
        limit : `int` | `None`
            Maximum cards to return. None means every match.
        offset : `int` | `None`
            Cards to skip first, for paging.
        **filters
            Any of the filters `_filters` accepts. Passing none returns
            every visible card.

        Returns
        -------
        `list[CardRow]`
            Matching cards, or an empty list.
        """
        return await self._fetch_where(
            *self._filters(**filters),
            load   = load,
            limit  = limit,
            offset = offset,
        )

    async def count_matching(self, **filters) -> int:
        """
        Return how many cards match a filter set.

        The companion to `find`: a paged read cannot report a total, and
        the caller needs one to show "page 2 of 9". Runs the same clauses
        `find` would, so the total always describes the same rows.

        Parameters
        ----------
        **filters
            Any of the filters `_filters` accepts.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(*self._filters(**filters))

    async def artists(self) -> list[str]:
        """
        Return every distinct artist credited on a visible card.

        Sorted, distinct, and read straight from the column rather than
        by loading cards and collecting the field — an autocomplete over
        artists wants a few thousand short strings, not a few thousand
        rows.

        Returns
        -------
        `list[str]`
            Artist names, alphabetically, excluding cards with no credit.
        """
        result = await self.session.execute(
            select(CardRow.artist)
            .where(*self._scope(), CardRow.artist.is_not(None))
            .distinct()
            .order_by(CardRow.artist)
        )
        return list(result.scalars().all())

    # ── Search ────────────────────────────────────────────────────────────────

    async def search(
        self,
        query: str,
        /, *,
        limit:  int = 25,
        secret: bool | None = None,
        load:   list[CardRelation] | None = None,
    ) -> list[CardRow]:
        """
        Return cards whose name matches the query.

        Parameters
        ----------
        query : `str`
            The search string, matched case-insensitively against the
            card name.
        limit : `int`
            Maximum number of results. Defaults to 25.
        secret : `bool` | `None`
            Filter by secret status.
        load : `list[CardRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[CardRow]`
            Matching cards ordered by name, up to `limit`.
        """
        return await super().search(
            query, *self._secret(secret), limit=limit, load=load
        )
