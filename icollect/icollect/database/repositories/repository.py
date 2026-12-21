from __future__ import annotations
from collections.abc import Collection
from typing import (
    TYPE_CHECKING,
    ClassVar,
    Iterable,
)

from sqlalchemy.exc import IntegrityError
from sqlalchemy import (
    select,
    update,
    delete,
    func,
    or_,
)

from database.errors import DeleteRestrictedError
from database.models.mixins import SoftDeleteMixin

if TYPE_CHECKING:
    from sqlalchemy import (
        ColumnExpressionArgument,
        Select,
    )
    from sqlalchemy.orm.interfaces import ORMOption
    from database.types import (
        AsyncSession,
        RelationMap,
    )


__all__ = (
    "Repository",
    "CrudRepository",
    "SoftDeleteRepository",
    "SearchableRepository",
    "OwnedRowsRepository",
    "AppendOnlyRepository",
)


class Repository[Model]:
    """
    Query primitives shared by every repository.

    Owns nothing public — subclasses build their read methods out of
    `_select`, `_fetch_one`, `_fetch_all` and `_count`. Raw data access
    only, no business logic.

    Visibility
    ----------
    `_scope` is the single seam that decides which rows a repository can
    see. Every primitive here runs through it, so a subclass that adds a
    standing restriction — soft delete being the obvious one — states it
    once and every read, filter and count inherits it. There is no
    second helper to remember, which is the point: forgetting it is not
    expressible.

    Attributes
    ----------
    MODEL : `type[Model]`
        The mapped class this repository reads.
    RELATIONS : `RelationMap`
        Relation name to loader, for `load=[...]` arguments. Names not
        listed here are rejected.
    ORDER_BY : `tuple[str, ...]`
        Column names applied as the default ordering of multi-row reads.
        Empty means the database's own order.
    ORDER_DESC : `bool`
        Whether `ORDER_BY` is applied descending. False for catalog rows,
        where the natural order is release order; True for logs, where
        every read wants the newest entries first.
    """

    MODEL: type[Model]

    RELATIONS: ClassVar[RelationMap] = {}

    ORDER_BY: ClassVar[tuple[str, ...]] = ()

    ORDER_DESC: ClassVar[bool] = False

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def __init_subclass__(cls, **kwargs) -> None:
        """
        Validate a subclass's declarations at import time.

        `ORDER_BY` and `SEARCH_FIELDS` name columns as strings, which
        would otherwise fail with an AttributeError on first call — in
        production, not at startup.
        """
        super().__init_subclass__(**kwargs)

        model = getattr(cls, "MODEL", None)
        if model is None:
            return  # an intermediate tier, not a concrete repository

        for attribute in ("ORDER_BY", "SEARCH_FIELDS"):
            for column in getattr(cls, attribute, ()):
                if not hasattr(model, column):
                    raise AttributeError(
                        f"{cls.__name__}.{attribute} names {column!r}, "
                        f"which is not a column on {model.__name__}"
                    )

    # ── Visibility ────────────────────────────────────────────────────────────

    def _scope(self) -> tuple[ColumnExpressionArgument[bool], ...]:
        """
        Predicates restricting which rows this repository can see.

        Returns
        -------
        `tuple[ColumnExpressionArgument[bool], ...]`
            Empty at this level — every row is visible. Subclasses
            extend via `(*super()._scope(), ...)`.
        """
        return ()

    # ── Optional Filters ──────────────────────────────────────────────────────
    #
    # Almost every read on a concrete repository takes one or more
    # optional narrowings — a copy's owner, a card's secrecy, a draw's
    # pool — where None means "no filter at all" rather than "match
    # NULL". Each repository used to hand-roll that as a private
    # `_owned_by` / `_secret` / `_from_source` staticmethod returning a
    # tuple of clauses, three copies of the same four lines. Stated once
    # here, a concrete read spreads them straight into `_fetch_where`.

    @staticmethod
    def _eq(
        column: ColumnExpressionArgument,
        value:  object | None,
    ) -> tuple[ColumnExpressionArgument[bool], ...]:
        """
        Render an optional equality filter as clauses.

        Parameters
        ----------
        column : `ColumnExpressionArgument`
            The column to compare.
        value : `object` | `None`
            The value to match. None applies no filter.

        Returns
        -------
        `tuple[ColumnExpressionArgument[bool], ...]`
            One clause, or none when `value` is None.
        """
        if value is None:
            return ()
        return (column == value,)

    @staticmethod
    def _is(
        column: ColumnExpressionArgument,
        value:  bool | None,
    ) -> tuple[ColumnExpressionArgument[bool], ...]:
        """
        Render an optional tri-state boolean filter as clauses.

        Uses `IS` rather than `=`, so the clause reads correctly against a
        nullable boolean column. The tri-state is the point: True and
        False are both filters, None is the absence of one.

        Parameters
        ----------
        column : `ColumnExpressionArgument`
            The boolean column to test.
        value : `bool` | `None`
            True or False to filter by, None to apply no filter.

        Returns
        -------
        `tuple[ColumnExpressionArgument[bool], ...]`
            One clause, or none when `value` is None.
        """
        if value is None:
            return ()
        return (column.is_(value),)
    
    @staticmethod
    def _in(
        column: ColumnExpressionArgument,
        values: Collection[object] | None,
    ) -> tuple[ColumnExpressionArgument[bool], ...]:
        """
        Render an optional membership filter as clauses.

        Uses SQL IN to match a column against a collection of values.
        None applies no filter, while an empty collection produces a
        false clause so that no rows match.

        Parameters
        ----------
        column : `ColumnExpressionArgument`
            The column to compare.
        values : `Collection[object]` | `None`
            Values to match. None applies no filter; an empty collection
            matches no rows.

        Returns
        -------
        `tuple[ColumnExpressionArgument[bool], ...]`
            One clause, or none when `values` is None.
        """
        if values is None:
            return ()
        if not values:
            return (column.in_([]),)
        return (column.in_(values),)

    @staticmethod
    def _overlaps(
        column: ColumnExpressionArgument,
        mask:   int | None,
    ) -> tuple[ColumnExpressionArgument[bool], ...]:
        """
        Render an optional bitmask-overlap filter as clauses.

        Matches rows sharing at least one bit with `mask`. A zero mask —
        `CardEnergy.NONE`, `CardSubtypes.NONE` — shares no bits with
        anything and so is treated as no filter rather than as a clause
        that matches nothing, which is what every caller means by it.

        Parameters
        ----------
        column : `ColumnExpressionArgument`
            The bitmask column to test.
        mask : `int` | `None`
            The bits to test for. None or zero applies no filter.

        Returns
        -------
        `tuple[ColumnExpressionArgument[bool], ...]`
            One clause, or none when `mask` is None or zero.
        """
        if not mask:
            return ()
        return (column.op("&")(mask) != 0,)

    # ── Query Construction ───────────────────────────────────────────────────

    def _select(self) -> Select:
        """
        Select over the visible rows of this repository's model.

        Returns
        -------
        `Select`
            `select(MODEL)` narrowed by `_scope()`.
        """
        return select(self.MODEL).where(*self._scope())

    def _ordered(self, query: Select) -> Select:
        """
        Apply this repository's default ordering to a select.

        Parameters
        ----------
        query : `Select`
            The select to order.

        Returns
        -------
        `Select`
            The select ordered by `ORDER_BY`, or unchanged when no
            default ordering is declared.
        """
        if not self.ORDER_BY:
            return query
        columns = (getattr(self.MODEL, column) for column in self.ORDER_BY)
        if self.ORDER_DESC:
            columns = (column.desc() for column in columns)
        return query.order_by(*columns)

    def _paginated(
        self,
        query:  Select,
        *,
        limit:  int | None = None,
        offset: int | None = None,
    ) -> Select:
        """
        Apply an optional window to a select.

        Both bounds are optional and independent: a limit with no offset
        is "the first n", an offset with no limit is "everything after
        the first n". Applied here rather than by each caller so that
        `LIMIT` always lands after `ORDER BY` — a limit over an unordered
        select returns an arbitrary subset, which is the kind of bug that
        only shows up once a table grows.

        Parameters
        ----------
        query : `Select`
            The select to window.
        limit : `int` | `None`
            Maximum rows to return. None means no limit.
        offset : `int` | `None`
            Rows to skip first. None and 0 both mean skip nothing.

        Returns
        -------
        `Select`
            The windowed select, or unchanged when neither bound is given.
        """
        if offset:
            query = query.offset(offset)
        if limit is not None:
            query = query.limit(limit)
        return query

    def _load_options(self, load: Iterable[str] | None) -> list[ORMOption]:
        """
        Resolve relation names into eager-load options.

        Parameters
        ----------
        load : `Iterable[str]` | `None`
            Relation names as declared in `RELATIONS`. None or empty
            means no eager loading.

        Returns
        -------
        `list[ORMOption]`
            The corresponding loader options.

        Raises
        ------
        `KeyError`
            If a name is not declared in `RELATIONS`.
        """
        if not load:
            return []
        return [self.RELATIONS[name]() for name in load]

    # ── Execution ─────────────────────────────────────────────────────────────

    async def _fetch_one(self, query: Select) -> Model | None:
        """
        Execute a select expected to match at most one row.

        Parameters
        ----------
        query : `Select`
            The select to execute.

        Returns
        -------
        `Model` | `None`
            The matching row, or None if nothing matched.
        """
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def _fetch_all(self, query: Select) -> list[Model]:
        """
        Execute a select and return every matching row.

        Parameters
        ----------
        query : `Select`
            The select to execute.

        Returns
        -------
        `list[Model]`
            Every matching row, or an empty list.
        """
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def _fetch_where(
        self,
        *where: ColumnExpressionArgument[bool],
        load:   Iterable[str] | None = None,
        limit:  int | None = None,
        offset: int | None = None,
    ) -> list[Model]:
        """
        Return every visible row matching the given filters, in this
        repository's default order.

        The shape almost every `get_by_*` method wants, so those become
        a single delegating line instead of a five-line query rebuild.

        Parameters
        ----------
        *where : `ColumnExpressionArgument[bool]`
            Filters AND'd together on top of `_scope()`.
        load : `Iterable[str]` | `None`
            Relations to eagerly load.
        limit : `int` | `None`
            Maximum rows to return. None means every match.
        offset : `int` | `None`
            Rows to skip first, for paging. None means skip nothing.

        Returns
        -------
        `list[Model]`
            Matching rows, or an empty list.
        """
        return await self._fetch_all(
            self._paginated(
                self._ordered(self._select().where(*where))
                .options(*self._load_options(load)),
                limit  = limit,
                offset = offset,
            )
        )

    async def _count(
        self,
        *where:   ColumnExpressionArgument[bool],
        joins:    Iterable = (),
        distinct: bool = False,
    ) -> int:
        """
        Count visible rows matching zero or more filters.

        `_scope()` is applied before `where`, so a subclass's counting
        methods inherit its visibility rules automatically.

        Parameters
        ----------
        *where : `ColumnExpressionArgument[bool]`
            Filters AND'd together. None given counts every visible row.
        joins : `Iterable`
            Relationship attributes to join before filtering, in order.
            Needed for filters on a related table's columns.
        distinct : `bool`
            Count distinct primary keys rather than rows. Required
            whenever `joins` can fan a single row out into several.

        Returns
        -------
        `int`
            The count.
        """
        column = func.count(func.distinct(self.MODEL.id)) if distinct else func.count()
        query = select(column).select_from(self.MODEL)

        for relationship in joins:
            query = query.join(relationship)

        result = await self.session.execute(query.where(*self._scope(), *where))
        return result.scalar_one()


class CrudRepository[Model, Key](
    Repository[Model]
):
    """
    The row lifecycle: create, read one, read all, update, delete, count.

    Every method resolves against `MODEL`, so a subclass declares what
    it maps and inherits the whole lifecycle rather than restating it.

    Attributes
    ----------
    ENTITY : `str`
        Singular name of the thing this repository owns, used in error
        messages — ``"series"``, ``"card"``.
    RESTRICTED_BY : `str` | `None`
        Name of the child that blocks a hard delete, used in the same
        messages. None means nothing references this model.
    """

    ENTITY: ClassVar[str]

    RESTRICTED_BY: ClassVar[str | None] = None

    # ── Create ────────────────────────────────────────────────────────────────

    async def create(self, **fields) -> Model:
        """
        Insert a new row.

        Parameters
        ----------
        **fields
            Column values for the new row.

        Returns
        -------
        `Model`
            The newly created row.
        """
        row = self.MODEL(**fields)
        self.session.add(row)
        await self.session.flush()
        return row

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get(
        self,
        id:    Key,
        /, *,
        load:  Iterable[str] | None = None,
    ) -> Model | None:
        """
        Return a single visible row by ID.

        Parameters
        ----------
        id : `Key`
            The ID of the row to retrieve.
        load : `Iterable[str]` | `None`
            Relations to eagerly load, as declared in `RELATIONS`.

        Returns
        -------
        `Model` | `None`
            The matching row, or None if not found.
        """
        return await self._fetch_one(
            self._select()
            .where(self.MODEL.id == id)
            .options(*self._load_options(load))
        )

    async def get_all(
        self,
        *,
        load:   Iterable[str] | None = None,
        limit:  int | None = None,
        offset: int | None = None,
    ) -> list[Model]:
        """
        Return every visible row, in this repository's default order.

        Parameters
        ----------
        load : `Iterable[str]` | `None`
            Relations to eagerly load.
        limit : `int` | `None`
            Maximum rows to return. None means every row.
        offset : `int` | `None`
            Rows to skip first, for paging. None means skip nothing.

        Returns
        -------
        `list[Model]`
            Every visible row, or an empty list.
        """
        return await self._fetch_where(load=load, limit=limit, offset=offset)

    # ── Update ────────────────────────────────────────────────────────────────

    async def update(self, id: Key, /, **fields) -> Model | None:
        """
        Update a visible row's columns.

        Parameters
        ----------
        id : `Key`
            The ID of the row to update.
        **fields
            Column values to set.

        Returns
        -------
        `Model` | `None`
            The updated row, or None if no visible row has that ID.
        """
        row = await self.get(id)
        if row is None:
            return None

        for key, value in fields.items():
            setattr(row, key, value)

        await self.session.flush()
        return row

    # ── Delete ────────────────────────────────────────────────────────────────

    async def delete(self, id: Key, /) -> None:
        """
        Permanently delete a row by ID. A missing ID is a no-op.

        Parameters
        ----------
        id : `Key`
            The ID of the row to delete.

        Raises
        ------
        `DeleteRestrictedError`
            If a child row still references this one. The row, and
            anything `_before_delete` would have removed, is left
            exactly as it was.
        """
        try:
            # A SAVEPOINT, because `_before_delete` may remove owned
            # children before the parent goes. If the parent then turns
            # out to be restricted, those children have to come back —
            # otherwise a *refused* delete would still have destroyed
            # data. Rolling back to the savepoint leaves the caller's
            # own transaction untouched.
            async with self.session.begin_nested():
                await self._before_delete(id)
                await self.session.execute(
                    delete(self.MODEL).where(self.MODEL.id == id)
                )
        except IntegrityError as error:
            # RESTRICTED_BY is None on models nothing is declared to
            # reference — a constraint firing there is a surprise, so
            # say so rather than rendering "None still reference it".
            raise DeleteRestrictedError(
                self.ENTITY, id, self.RESTRICTED_BY or "other rows"
            ) from error

    async def _before_delete(self, id: Key, /) -> None:
        """
        Clear rows owned by this one that the database will not cascade.

        A hard delete is a bulk DELETE, which bypasses ORM cascades —
        so a child declared `cascade="all, delete-orphan"` but lacking
        `ondelete` on its foreign key has to be removed here, or the
        parent can never be deleted at all.

        Parameters
        ----------
        id : `Key`
            The ID of the row about to be deleted.
        """

    # ── Counts ────────────────────────────────────────────────────────────────

    async def count(self) -> int:
        """
        Return the number of visible rows.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count()


class SoftDeleteRepository[Model: SoftDeleteMixin, Key](
    CrudRepository[Model, Key]
):
    """
    Soft delete on top of the lifecycle.

    Narrows `_scope()` to active rows, which is what keeps every
    inherited read *and* every filter a subclass adds from seeing
    deleted rows — including counts, which is where hand-written
    repositories tend to drift.

    Deleted rows are reachable only through the `*_deleted` methods,
    which step outside the scope deliberately.
    """

    # ── Visibility ────────────────────────────────────────────────────────────

    def _scope(self) -> tuple[ColumnExpressionArgument[bool], ...]:
        """
        Restrict every inherited read and count to active rows.
        """
        return (*super()._scope(), self.MODEL.deleted_at.is_(None))

    def _select_deleted(self) -> Select:
        """
        Select over soft-deleted rows only.

        Deliberately bypasses `_scope()` — a deleted row is outside the
        visible scope by definition.

        Returns
        -------
        `Select`
            `select(MODEL)` restricted to rows with `deleted_at` set.
        """
        return select(self.MODEL).where(self.MODEL.deleted_at.is_not(None))

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_deleted(
        self,
        id:    Key,
        /, *,
        load:  Iterable[str] | None = None,
    ) -> Model | None:
        """
        Return a single soft-deleted row by ID.

        Parameters
        ----------
        id : `Key`
            The ID of the row to retrieve.
        load : `Iterable[str]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `Model` | `None`
            The matching row, or None if not found or not deleted.
        """
        return await self._fetch_one(
            self._select_deleted()
            .where(self.MODEL.id == id)
            .options(*self._load_options(load))
        )

    async def get_all_deleted(
        self,
        *,
        load: Iterable[str] | None = None,
    ) -> list[Model]:
        """
        Return every soft-deleted row, in this repository's default order.

        Parameters
        ----------
        load : `Iterable[str]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[Model]`
            Every soft-deleted row, or an empty list.
        """
        return await self._fetch_all(
            self._ordered(self._select_deleted())
            .options(*self._load_options(load))
        )

    # ── Delete ────────────────────────────────────────────────────────────────

    async def soft_delete(self, id: Key, /) -> Model | None:
        """
        Soft delete a row by stamping its `deleted_at`. Idempotent.

        Parameters
        ----------
        id : `Key`
            The ID of the row to soft delete.

        Returns
        -------
        `Model` | `None`
            The soft-deleted row, or None if no row has that ID.
        """
        await self.session.execute(
            update(self.MODEL)
            .where(self.MODEL.id == id)
            .values(deleted_at=func.now())
        )
        return await self.get_deleted(id)

    async def restore(self, id: Key, /) -> Model | None:
        """
        Restore a soft-deleted row by clearing its `deleted_at`.

        Parameters
        ----------
        id : `Key`
            The ID of the row to restore.

        Returns
        -------
        `Model` | `None`
            The restored row, or None if no row has that ID.
        """
        await self.session.execute(
            update(self.MODEL)
            .where(self.MODEL.id == id)
            .values(deleted_at=None)
        )
        return await self.get(id)

    # ── Counts ────────────────────────────────────────────────────────────────

    async def count_deleted(self) -> int:
        """
        Return the number of soft-deleted rows.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count_deleted()

    async def _count_deleted(
        self,
        *where: ColumnExpressionArgument[bool],
    ) -> int:
        """
        Count soft-deleted rows matching zero or more filters.

        The counting counterpart to `_select_deleted`, and deliberately
        not `_count` — that one applies `_scope()`, which excludes
        exactly the rows being counted here. A subclass narrowing the
        deleted set ("deleted before this cutoff") delegates rather than
        rebuilding the query and risking the scope creeping back in.

        Parameters
        ----------
        *where : `ColumnExpressionArgument[bool]`
            Filters AND'd on top of "is soft-deleted". None given counts
            every soft-deleted row.

        Returns
        -------
        `int`
            The count.
        """
        result = await self.session.execute(
            select(func.count())
            .select_from(self.MODEL)
            .where(self.MODEL.deleted_at.is_not(None), *where)
        )
        return result.scalar_one()


class SearchableRepository[Model](
    Repository[Model]
):
    """
    Case-insensitive partial-match search over declared text columns.

    A sibling of `SoftDeleteRepository`, not a descendant — searchability
    and soft deletion are independent traits, and a model may have
    either, both, or neither.

    Because `search` builds on `_select()`, it picks up whatever
    visibility rules the concrete repository happens to compose in. Mixed
    with `SoftDeleteRepository` it skips deleted rows; on its own it
    searches everything. Neither tier knows about the other.

    Attributes
    ----------
    SEARCH_FIELDS : `tuple[str, ...]`
        Text columns matched against the query, in order. The first also
        supplies the result ordering.
    """

    SEARCH_FIELDS: ClassVar[tuple[str, ...]] = ("name",)

    async def search(
        self,
        query: str,
        /,
        *where: ColumnExpressionArgument[bool],
        limit: int = 25,
        load:  Iterable[str] | None = None,
    ) -> list[Model]:
        """
        Return rows whose searchable columns match the query.

        Parameters
        ----------
        query : `str`
            The search string, matched as a case-insensitive substring.
        *where : `ColumnExpressionArgument[bool]`
            Extra filters, so a subclass can narrow the search — by
            `CardRow.is_secret`, say — by delegating rather than rebuilding
            the query.
        limit : `int`
            Maximum number of results. Defaults to 25.
        load : `Iterable[str]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[Model]`
            Matching rows ordered by the first search column, up to
            `limit`, or an empty list.
        """
        columns = [getattr(self.MODEL, field) for field in self.SEARCH_FIELDS]
        return await self._fetch_all(
            self._select()
            .where(or_(*(column.ilike(f"%{query}%") for column in columns)), *where)
            .options(*self._load_options(load))
            .order_by(columns[0])
            .limit(limit)
        )


class OwnedRowsRepository[Model, Key, Child](
    CrudRepository[Model, Key]
):
    """
    A parent whose rows own child rows with no independent existence.

    A card's Pokedex numbers and a set's rarity chances are the same
    thing twice: rows that are never addressed on their own, are written
    as part of writing the parent, and have to be swept up when the
    parent is hard-deleted. Both repositories had grown their own
    `_add_*` / `_replace_*` / `_before_delete` trio — identical but for
    the model and the column name.

    A subclass declares the child and the foreign key, implements
    `_child_rows` to turn whatever shape its callers pass (a list of
    numbers, a rarity-to-chance mapping) into rows, and inherits the
    mechanics. It still writes its own `create` / `update` signatures,
    because the keyword belongs to the domain — `pokedex=`, `rarities=` —
    and calling it `children=` everywhere would be worse for every
    caller.

    Why the children are cleared by hand
    ------------------------------------
    A hard delete is a bulk DELETE, which bypasses ORM cascades — so a
    `cascade="all, delete-orphan"` relationship whose foreign key carries
    no `ondelete` clears nothing, and the parent is simply undeletable.
    `_before_delete` runs inside the SAVEPOINT that
    `CrudRepository.delete` opens, so a delete that turns out to be
    restricted takes the children back with it.

    Attributes
    ----------
    CHILD : `type[Child]`
        The owned mapped class.
    CHILD_KEY : `str`
        Name of the column on `CHILD` holding the parent's ID.
    """

    CHILD:     ClassVar[type]
    CHILD_KEY: ClassVar[str]

    # ── Declaration ───────────────────────────────────────────────────────────

    def __init_subclass__(cls, **kwargs) -> None:
        """
        Check the child declaration alongside the parent's own.

        `CHILD_KEY` is a string naming a column, so a typo would
        otherwise surface as an `AttributeError` from inside a delete —
        the one place a failure is most expensive.
        """
        super().__init_subclass__(**kwargs)

        child = getattr(cls, "CHILD", None)
        if child is None:
            return  # an intermediate tier, not a concrete repository

        key = getattr(cls, "CHILD_KEY", None)
        if key is None or not hasattr(child, key):
            raise AttributeError(
                f"{cls.__name__}.CHILD_KEY names {key!r}, which is not a "
                f"column on {child.__name__}"
            )

    def _child_rows(self, parent_id: Key, payload, /) -> Iterable[Child]:
        """
        Build the child rows for a parent from a caller's payload.

        Parameters
        ----------
        parent_id : `Key`
            The parent these rows belong to.
        payload
            Whatever shape the subclass's `create` / `update` accepts.

        Returns
        -------
        `Iterable[Child]`
            The rows to insert, not yet added to the session.
        """
        raise NotImplementedError

    # ── Write ─────────────────────────────────────────────────────────────────

    def _add_owned(self, parent_id: Key, payload, /) -> None:
        """
        Add a parent's child rows to the session, unflushed.

        Parameters
        ----------
        parent_id : `Key`
            The parent the rows belong to.
        payload
            The child data, in the subclass's own shape.
        """
        for row in self._child_rows(parent_id, payload):
            self.session.add(row)

    async def _replace_owned(self, parent_id: Key, payload, /) -> None:
        """
        Drop a parent's existing child rows and add the given ones,
        unflushed.

        Parameters
        ----------
        parent_id : `Key`
            The parent whose rows are being replaced.
        payload
            The replacement child data. An empty payload clears them.
        """
        await self._clear_owned(parent_id)
        self._add_owned(parent_id, payload)

    async def _clear_owned(self, parent_id: Key, /) -> None:
        """
        Delete every child row belonging to a parent.

        Parameters
        ----------
        parent_id : `Key`
            The parent whose rows to clear.
        """
        await self.session.execute(
            delete(self.CHILD).where(self._child_key == parent_id)
        )

    # ── Read ──────────────────────────────────────────────────────────────────

    async def get_owned(self, parent_id: Key, /) -> list[Child]:
        """
        Return a parent's child rows.

        Deliberately outside `_scope()`: a child has no `deleted_at` of
        its own, and hiding a soft-deleted parent's children would make
        them unrecoverable on restore.

        Parameters
        ----------
        parent_id : `Key`
            The parent to read children for.

        Returns
        -------
        `list[Child]`
            The child rows, or an empty list.
        """
        result = await self.session.execute(
            select(self.CHILD).where(self._child_key == parent_id)
        )
        return list(result.scalars().all())

    async def get_all_owned(self) -> list[Child]:
        """
        Return every child row across every parent.

        One query for what a per-parent loop would ask N times — the
        shape a cache build wants.

        Returns
        -------
        `list[Child]`
            All child rows, or an empty list.
        """
        result = await self.session.execute(select(self.CHILD))
        return list(result.scalars().all())

    # ── Delete ────────────────────────────────────────────────────────────────

    async def _before_delete(self, id: Key, /) -> None:
        """
        Clear the parent's child rows ahead of the parent itself.

        Parameters
        ----------
        id : `Key`
            The parent about to be deleted.
        """
        await self._clear_owned(id)

    # ── Internals ─────────────────────────────────────────────────────────────

    @property
    def _child_key(self):
        """The `CHILD` column holding the parent's ID."""
        return getattr(self.CHILD, self.CHILD_KEY)


class AppendOnlyRepository[Model, Key](
    Repository[Model]
):
    """
    An immutable log: rows are written once and only ever read back.

    Deliberately not a `CrudRepository`. A history row records that
    something happened, so `update` and `delete` are not operations it
    should have — inheriting them and overriding each to raise would
    still put them in every subclass's surface and in every completion
    list. Not inheriting them is the stronger statement: the log has no
    mutation API to reach for.

    Reads default to newest-first (`ORDER_DESC = True`), because every
    caller of a log wants the recent end of it. `limit` is therefore a
    real filter rather than an arbitrary truncation, which is what the
    draw system's recency windows depend on.

    No foreign keys, no relationships
    ---------------------------------
    The models behind these repositories hold plain IDs, not references.
    A draw happened whether or not the copy it produced still exists or
    the player who made it still has an account, so the log must not be
    reachable by cascade and must not be joinable to rows that may be
    gone. That is a property of the schema, but it is also why nothing
    here eagerly loads anything: there is nothing to load.
    """

    ORDER_BY: ClassVar[tuple[str, ...]] = ("id",)

    ORDER_DESC: ClassVar[bool] = True

    # ── Write ─────────────────────────────────────────────────────────────────

    async def create(self, **fields) -> Model:
        """
        Append an entry to the log.

        Parameters
        ----------
        **fields
            Column values for the new entry.

        Returns
        -------
        `Model`
            The newly written entry, with its generated ID populated.
        """
        row = self.MODEL(**fields)
        self.session.add(row)
        await self.session.flush()
        return row

    # ── Read ──────────────────────────────────────────────────────────────────

    async def get(self, id: Key, /) -> Model | None:
        """
        Return a single entry by ID.

        Parameters
        ----------
        id : `Key`
            The ID of the entry to retrieve.

        Returns
        -------
        `Model` | `None`
            The entry, or None if there is no such entry.
        """
        return await self._fetch_one(self._select().where(self.MODEL.id == id))

    async def get_all(
        self,
        *,
        limit:  int | None = None,
        offset: int | None = None,
    ) -> list[Model]:
        """
        Return entries, newest first.

        Parameters
        ----------
        limit : `int` | `None`
            Maximum entries to return. None means the whole log.
        offset : `int` | `None`
            Entries to skip first, for paging.

        Returns
        -------
        `list[Model]`
            The entries, newest first, or an empty list.
        """
        return await self._fetch_where(limit=limit, offset=offset)

    async def get_latest(self) -> Model | None:
        """
        Return the most recent entry in the log.

        Returns
        -------
        `Model` | `None`
            The newest entry, or None if the log is empty.
        """
        rows = await self._fetch_where(limit=1)
        return rows[0] if rows else None

    # ── Counts ────────────────────────────────────────────────────────────────

    async def count(self) -> int:
        """
        Return the number of entries in the log.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count()
