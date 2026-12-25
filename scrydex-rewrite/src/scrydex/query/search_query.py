from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.errors import QueryError

from .build import clauses_of
from .group import Group
from .lucene import to_q
from .op import Op
from .sql import to_where
from .tree import bound, local_only, stable

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import Mapping
    from pydantic import BaseModel
    from .group import Node


__all__ = (
    "SearchQuery",
)


class SearchQuery[ModelT: BaseModel]:
    """A filter over one model's collection. All clauses must match.

    Parameters
    ----------
    model : `type[ModelT]`
        The model whose fields the keys are resolved against.
    params : `Mapping[str, Any]`
        Field paths mapped to a `SearchTerm` or a bare value. A bare string
        matches loosely and an enum member exactly. A sub-model's field is
        written as a nested mapping or a dotted key.

    Raises
    ------
    `QueryError`
        If a field path cannot resolve, an enum member belongs to the wrong
        vocabulary, a term has no usable value, or no clauses are given.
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
        """Return whether the API and the database would match the same."""
        return stable(self._tree)

    def scope(self) -> frozenset[str] | None:
        """Return the expansion IDs the query is confined to.

        Returns
        -------
        `frozenset[str]` | `None`
            The IDs from `exact` and `any_of` clauses on ``expansion.id``, or
            `None` where nothing bounds the query.
        """
        return bound(self._tree)

    def to_sql(self, column: str = "data") -> tuple[str, list[Any]]:
        """Return the query as a SQLite ``WHERE`` fragment and its bound
        values.

        Parameters
        ----------
        column : `str`
            The column holding the stored payload, qualified as the statement
            spells it.
        """
        return to_where(self._tree, column)

    def local_only(self) -> bool:
        """Return whether any clause uses a local-only operator."""
        return local_only(self._tree)

    def __repr__(self) -> str:
        """Return the API query, or the SQL of one the API has no form for."""
        if self.local_only():
            where, binds = self.to_sql()
            shown = f"local, {where!r}, {binds!r}"
        else:
            shown = repr(self.to_q())
        return f"SearchQuery[{self._model.__name__}]({shown})"
