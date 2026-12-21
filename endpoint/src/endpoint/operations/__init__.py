"""Holds the descriptors an SDK declares its API calls with.

`@operation` declares a blocking call and `@async_operation` an awaited
one.

The mode split exists because Python has no conditional type. One
declaration cannot type as `Page[Card]` under a blocking client and
`Coroutine[Any, Any, Page[Card]]` under an async one, so the two trees
are declared separately. ``docs/execution.md`` records what that costs
and how a generated twin avoids writing it twice.
"""
from .blocking import Operation
from .awaited import AsyncOperation
from .declarator import AsyncDeclarator
from .decorators import (
    async_operation,
    operation,
)


__all__ = (
    "AsyncDeclarator",
    "async_operation",
    "AsyncOperation",
    "Operation",
    "operation",
)
