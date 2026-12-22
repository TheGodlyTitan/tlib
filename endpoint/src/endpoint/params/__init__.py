"""Holds the markers saying where an argument belongs in a request.

A marker names the path, the query string, a header, or the body. An SDK
writes one inside `Annotated`:

```python
limit: Annotated[int, Query()] = 20
```
"""
from .location import Location
from .base import Param
from .path import Path
from .query import Query
from .header import Header
from .body import Body


__all__ = (
    "Location",
    "Header",
    "Param",
    "Query",
    "Body",
    "Path",
)
