"""Search terms and streamed results for API and local queries.

Search methods build queries from filter fields. The same filters can
render to the API's ``q`` parameter or a SQLite ``WHERE`` fragment.

Notes
-----
See ``docs/queries.md`` for the differences between the two renderers.
"""
from .terms import *
from .query import *
from .results import *


__all__ = (
    "SearchResults",
    "SearchTerm",
    "Source",
    "startswith",
    "endswith",
    "contains",
    "between",
    "has_all",
    "none_of",
    "missing",
    "any_of",
    "exists",
    "before",
    "after",
    "exact",
    "gte",
    "lte",
    "gt",
    "lt",
)
