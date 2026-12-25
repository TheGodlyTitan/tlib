from __future__ import annotations
from typing import TYPE_CHECKING

from .library_error import LibraryError

if TYPE_CHECKING:
    from collections.abc import Sequence
    from typing import Any


__all__ = (
    "QueryError",
)


class QueryError(LibraryError):
    """A search query that cannot be built or evaluated locally.

    Attributes
    ----------
    field : `str` | `None`
        Dotted field path, or `None` for a query-wide error.
    value : `Any`
        Supplied field value, or `None` when omitted.
    reason : `str`
        Why the query failed.
    suggestions : `tuple[str, ...]`
        Similar field names, empty when there are no suggestions.
    """

    def __init__(
        self,
        reason:      str,
        *,
        field:       str | None = None,
        value:       Any = None,
        suggestions: Sequence[str] = (),
    ) -> None:
        self.field       = field
        self.value       = value
        self.reason      = reason
        self.suggestions = tuple(suggestions)

        where = f"{field}: " if field is not None else ""
        hint = (
            f" Did you mean {" or ".join(map(repr, self.suggestions))}?"
            if self.suggestions else ""
        )
        super().__init__(f"{where}{reason}{hint}")
