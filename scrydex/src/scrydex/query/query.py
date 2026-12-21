"""The query object, and the two checks it makes before anything is
sent.

The query is built from the model: the field register is
`model_fields`, and the field's own annotation is the exact enum class a
closed vocabulary draws on. ``docs/queries.md`` records what a query the
API cannot read would otherwise cost.
"""
from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    TypeAliasType,
    get_origin,
    Annotated,
    get_args,
    Union,
)
from collections.abc import Mapping
from difflib import get_close_matches
from types import (
    UnionType,
    NoneType,
)
from enum import Enum
import logging

from scrydex.errors import QueryError

from .terms import (
    is_mode_stable,
    LOCAL_ONLY,
    Clause,
    Field,
    Group,
    term,
    Op,
)
from .lucene import to_q
from .sql import to_where

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import Iterator
    from pydantic import BaseModel
    from .terms import (
        SearchTerm,
        Node,
    )


__all__ = (
    "SearchQuery",
)

LOG = logging.getLogger(__name__)


class SearchQuery[ModelT: BaseModel]:
    """A filter over one model's collection, renderable two ways.

    All clauses must match.

    Parameters
    ----------
    model : `type[ModelT]`
        The model whose fields the keys are resolved against.
    params : `Mapping[str, Any]`
        Field paths mapped to a `SearchTerm` or a bare value. A bare
        string matches loosely and an enum member matches exactly.
        Represent sub-model fields with a nested mapping or a dotted key.
        Both spellings produce the same cache key.

    Raises
    ------
    `QueryError`
        If a field path cannot resolve, an enum member belongs to the
        wrong vocabulary, a term contains `None`, or no clauses are given.
    """

    __slots__ = ("_model", "_tree")

    def __init__(
        self,
        model:  type[ModelT],
        params: Mapping[str, Any],
    ) -> None:
        if not params:
            raise QueryError(
                "a query with no conditions matches the whole collection; "
                "get_all_cards and sync_cards are how one is bought",
            )

        clauses = tuple(clauses_of(model, params))
        if not clauses:
            raise QueryError(
                "a query whose only condition is an empty mapping names "
                "no field, which matches the whole collection",
            )

        self._model = model
        self._tree: Node = Group(Op.AND, clauses)

    @property
    def model(self) -> type[ModelT]:
        """Return the model this query searches."""
        return self._model

    def to_q(self) -> str:
        """Return the query as the API's ``q`` parameter.

        Raises
        ------
        `QueryError`
            If any clause uses a local-only operator.
        """
        return to_q(self._tree)

    def mode_stable(self) -> bool:
        """Return whether every term is mode-stable.

        Local-only terms are stable because they have a single source.
        Other terms are stable when both sources match the same values.
        """
        return stable(self._tree)

    def scope(self) -> frozenset[str] | None:
        """Return the expansion IDs an AND-only query is confined to.

        Returns
        -------
        `frozenset[str]` | `None`
            The IDs every match must be in, from `exact` and `any_of`
            clauses on ``expansion.id``. `None` where nothing bounds
            the query.
        """
        return bound(self._tree)

    def to_sql(self, column: str = "data") -> tuple[str, list[Any]]:
        """Return the query as a SQLite ``WHERE`` fragment and its bound
        values.

        Parameters
        ----------
        column : `str`
            The column holding the stored payload, qualified as the
            statement spells it.

        Returns
        -------
        `tuple[str, list[Any]]`
            The fragment, and one value per ``?`` in the order they
            appear.
        """
        return to_where(self._tree, column)

    def local_only(self) -> bool:
        """Return whether any clause uses a local-only operator."""
        return local_only(self._tree)

    def __repr__(self) -> str:
        """Return a representation containing the rendered API query."""
        return f"SearchQuery[{self._model.__name__}]({self.to_q()!r})"


EXPANSION_ID = ("expansion", "id")
"""The one field path routing reads, because it is the one coverage is
keyed by."""


def stable(node: Node) -> bool:
    """Return whether every clause is mode-stable."""
    if isinstance(node, Clause):
        return is_mode_stable(node.term)
    return all(stable(child) for child in node.children)


def local_only(node: Node) -> bool:
    """Return whether any clause uses a local-only operator."""
    if isinstance(node, Clause):
        return node.term.op in LOCAL_ONLY
    return any(local_only(child) for child in node.children)


def bound(node: Node) -> frozenset[str] | None:
    """Return the expansion IDs an AND spine confines its matches to.

    Several such clauses ANDed is an intersection, and a clause on any
    other field bounds nothing, so it is skipped rather than answering
    `None` for the whole spine.
    """
    if isinstance(node, Clause):
        if node.field.path != EXPANSION_ID:
            return None
        if node.term.op is Op.EXACT:
            return frozenset({str(node.term.values[0])})
        if node.term.op is Op.ANY_OF:
            return frozenset(str(value) for value in node.term.values)
        return None

    found: frozenset[str] | None = None
    for child in node.children:
        ids = bound(child)
        if ids is not None:
            found = ids if found is None else found & ids
    return found


def clauses_of(
    model:  type[BaseModel],
    params: Mapping[str, Any],
    prefix: str = "",
) -> Iterator[Clause]:
    """Yield clauses from the field paths in a mapping.

    ``{"expansion": {"id": exact("base1")}}`` is the dotted
    ``expansion.id`` written as a `TypedDict` entry, so it is flattened
    to the path `resolve` already takes. Flattened at any depth rather
    than one level, because `resolve` reads a path of any depth and a
    sub-model's params may name a sub-model of its own.

    A `SearchTerm` is a frozen dataclass and no searchable field is
    typed as a mapping, so a mapping here has one meaning.
    """
    for key, value in params.items():
        path = f"{prefix}{key}"
        if isinstance(value, Mapping):
            yield from clauses_of(model, value, f"{path}.")
        else:
            yield clause(model, path, value)


def clause(model: type[BaseModel], key: str, value: Any) -> Clause:
    """Return one field as a clause, or the reason it is refused."""
    field = resolve(model, key)
    asked = term(value)
    check_null(asked, key)
    check_vocabulary(field, asked, key)
    warn_loose_expansion_id(field, asked)
    return Clause(field, asked)


def check_null(asked: SearchTerm, key: str) -> None:
    """Refuse `None` as a value, which neither renderer can compare
    against.

    `to_q` spells it the literal ``field:None``, which the API ignores
    and serves at full price, and the API itself writes ``"None"`` where
    it means absent, so the term is not even inert. `to_sql` binds it to
    ``= ?``, which no row satisfies. The field being empty is
    `missing()`.

    Raises
    ------
    `QueryError`
        If the term carries `None` as a value.
    """
    if any(value is None for value in asked.values):
        raise QueryError(
            "None is not a value a search can compare against; "
            "write missing() to match records where the field is empty",
            field=key,
            value=None,
        )


def warn_loose_expansion_id(field: Field, asked: SearchTerm) -> None:
    """Warn where a bare `str` on ``expansion.id`` forfeits the free
    path.

    `SearchQuery.scope` reads `Op.EXACT` and `Op.ANY_OF` only, so a bare
    string bounds nothing and the query is bought however much of the
    expansion the database already holds.
    """
    if field.path != EXPANSION_ID or asked.op is not Op.EQ:
        return
    if not asked.values or isinstance(asked.values[0], Enum):
        return
    LOG.warning(
        "expansion.id=%r is a loose match, so it bounds the query to no "
        "expansion and the search is bought; write "
        "exact(%r) for the exact form routing can answer for free",
        asked.values[0],
        asked.values[0],
    )


def resolve(model: type[BaseModel], key: str) -> Field:
    """Return a dotted key as a resolved `Field`.

    Raises
    ------
    `QueryError`
        If a segment names no field, if a segment before the last is not
        a sub-model, or if the path crosses more than one list.
    """
    parts = tuple(key.split("."))
    current: Any = model
    list_at: int | None = None

    for index, part in enumerate(parts):
        fields = getattr(current, "model_fields", None)
        if fields is None:
            reached = ".".join(parts[:index])
            raise QueryError(
                f"{reached} holds no sub-fields, so {part!r} cannot be "
                f"searched through it",
                field=key,
            )
        if part not in fields:
            raise QueryError(
                f"{getattr(current, "__name__", current)} has no field "
                f"{part!r}",
                field=key,
                suggestions=get_close_matches(part, list(fields)),
            )

        current, crossed = unwrap(fields[part].annotation)
        if crossed:
            if list_at is not None:
                raise QueryError(
                    "a path crossing two lists cannot be searched",
                    field=key,
                )
            list_at = index

    return Field(parts, current, list_at)


def check_vocabulary(field: Field, asked: SearchTerm, key: str) -> None:
    """Refuse an enum member the field's own enum does not define.

    Checked by type and never by value: every enum in the SDK is a
    `StrEnum`, so two games' members of the same name compare equal
    and no comparison of values could tell them apart. A plain `str` is
    left alone, rendering loose, which is a search a caller legitimately
    wants.

    Raises
    ------
    `QueryError`
        If a value is an enum member of another enum than the field's.
    """
    expected = field.annotation
    if not (isinstance(expected, type) and issubclass(expected, Enum)):
        return

    for value in asked.values:
        if isinstance(value, Enum) and not isinstance(value, expected):
            raise QueryError(
                f"{type(value).__name__}.{value.name} is not a member of "
                f"{expected.__name__}, which is what this field takes",
                field=key,
                value=value,
            )


def unwrap(annotation: Any) -> tuple[Any, bool]:
    """Return an annotation with one level of list, `None` and
    `Annotated` taken off.

    Returns
    -------
    `tuple[Any, bool]`
        The leaf annotation, and whether a list was crossed to reach it.
        The annotation comes back untouched where the shape is not one
        of the three, so a caller that cannot read it skips its check
        rather than guessing.
    """
    ann     = annotation
    crossed = False

    while True:
        origin = get_origin(ann)

        if origin is Annotated:
            ann = get_args(ann)[0]
        elif origin in (Union, UnionType):
            named = [a for a in get_args(ann) if a is not NoneType]
            if len(named) != 1:
                return annotation, crossed
            ann = named[0]
        elif not crossed and is_list(ann):
            args = get_args(ann)
            if not args:
                return annotation, crossed
            ann     = args[0]
            crossed = True
        else:
            return ann, crossed


def is_list(annotation: Any) -> bool:
    """Return whether the annotation is a list, including through an alias."""
    origin = get_origin(annotation)
    if origin is list:
        return True
    # `ListOrEmpty[T]` and `StrList` are PEP 695 aliases over a list, so
    # the list is in the alias body rather than in the origin.
    if isinstance(origin, TypeAliasType):
        inner = origin.__value__
        while get_origin(inner) is Annotated:
            inner = get_args(inner)[0]
        return get_origin(inner) is list
    return False
