from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Op",
    "BOOLEAN",
    "MODE_STABLE",
    "LOCAL_ONLY",
)


class Op(StrEnum):
    """What a term asks of the field it is bound to."""

    EQ         = "eq"
    EXACT      = "exact"
    STARTSWITH = "startswith"
    ENDSWITH   = "endswith"
    CONTAINS   = "contains"
    GT         = "gt"
    GTE        = "gte"
    LT         = "lt"
    LTE        = "lte"
    BETWEEN    = "between"
    ANY_OF     = "any_of"
    NONE_OF    = "none_of"
    HAS_ALL    = "has_all"
    EXISTS     = "exists"
    MISSING    = "missing"

    AND = "and"


BOOLEAN = frozenset({Op.AND})
"""The operator that combines nodes rather than compares a field."""

# Loose text comparisons are left out: SQLite's LIKE folds case for ASCII only.
MODE_STABLE = frozenset({
    Op.EXACT,
    Op.GT,
    Op.GTE,
    Op.LT,
    Op.LTE,
    Op.BETWEEN,
    Op.EXISTS,
    Op.MISSING,
    Op.ANY_OF,
    Op.NONE_OF,
    Op.HAS_ALL,
})
"""The comparisons whose API and SQL renderings ask the same question."""

LOCAL_ONLY = frozenset({
    Op.ANY_OF,
    Op.NONE_OF,
    Op.HAS_ALL,
})
"""The comparisons the API has no form for."""
