"""Turning a search's parameters into clauses, and refusing bad ones."""
from __future__ import annotations
from typing import TYPE_CHECKING
from collections.abc import Mapping
from enum import Enum
import logging

from scrydex.errors import QueryError

from .clause import Clause
from .field_path import resolve
from .op import LOCAL_ONLY, Op
from .operands import read_operands
from .terms import term

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import Iterator
    from pydantic import BaseModel
    from .field import Field
    from .search_term import SearchTerm


__all__ = (
    "clauses_of",
    "EXPANSION_ID",
)


LOG = logging.getLogger(__name__)

EXPANSION_ID = ("expansion", "id")
"""The field path routing reads, which coverage is keyed by."""


def clauses_of(
    model:  type[BaseModel],
    params: Mapping[str, Any],
    prefix: str = "",
) -> Iterator[Clause]:
    """Yield clauses from the field paths in a mapping.

    A nested mapping such as ``{"expansion": {"id": ...}}`` is flattened, at
    any depth, to the dotted ``expansion.id``.
    """
    for key, value in params.items():
        path = f"{prefix}{key}"
        if isinstance(value, Mapping):
            yield from clauses_of(model, value, f"{path}.")
        else:
            yield clause_of(model, path, value)


def clause_of(model: type[BaseModel], key: str, value: Any) -> Clause:
    """Return one field as a clause, or raise the reason it is refused."""
    field = resolve(model, key)
    asked = term(value)
    check_values(asked, key)
    check_vocabulary(field, asked, key)
    asked = read_operands(field, asked)
    warn_loose_expansion_id(field, asked)
    return Clause(field, asked)


def check_values(asked: SearchTerm, key: str) -> None:
    """Refuse operands that neither renderer can compare against.

    Raises
    ------
    `QueryError`
        If the term carries `None`, or is a collection term with no values.
    """
    if any(value is None for value in asked.values):
        raise QueryError(
            "None is not a value a search can compare against; "
            "write missing() to match records where the field is empty",
            field=key,
            value=None,
        )
    if asked.op in LOCAL_ONLY and not asked.values:
        raise QueryError(f"{asked.op}() needs at least one value", field=key)


def check_vocabulary(field: Field, asked: SearchTerm, key: str) -> None:
    """Refuse an enum member the field's own enum does not define.

    Checked by type, since members of two `StrEnum` classes compare equal. A
    plain `str` is left alone.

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


def warn_loose_expansion_id(field: Field, asked: SearchTerm) -> None:
    """Warn that a bare `str` on ``expansion.id`` bounds the query to no
    expansion, so routing cannot answer it from the database.
    """
    if field.path != EXPANSION_ID or asked.op is not Op.EQ:
        return
    if isinstance(asked.values[0], Enum):
        return
    LOG.warning(
        "expansion.id=%r is a loose match, so it bounds the query to no "
        "expansion and the search is bought; write "
        "exact(%r) for the exact form routing can answer for free",
        asked.values[0],
        asked.values[0],
    )
