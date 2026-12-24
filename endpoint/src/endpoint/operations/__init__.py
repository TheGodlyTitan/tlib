"""Holds the descriptors an SDK declares its API calls with.

`@operation` declares a call, and the component it is on decides whether
that call blocks or is awaited.

An SDK serving both modes declares its components twice, because a
component may also hold ordinary methods and one body cannot both block
and await. ``docs/execution.md`` records what that costs and how a
generated twin avoids writing it twice.
"""
from .base import BaseOperation, fixed_key
from .format import Format
from .options import OperationOptions
from .declared import Operation
from .async_paged_call import AsyncPagedCall
from .declarator import Declarator
from .paged_call import PagedCall
from .decorators import operation


__all__ = (
    "OperationOptions",
    "AsyncPagedCall",
    "BaseOperation",
    "Declarator",
    "Operation",
    "operation",
    "fixed_key",
    "PagedCall",
    "Format",
)
