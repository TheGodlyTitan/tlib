"""Holds the page walk every pagination scheme shares.

Schemes differ in what names the next page: an offset, a cursor, a URL
in the body, a ``Link`` header. They agree on the loop around it, and on
needing a guard against a server that never stops. An SDK supplies the
two parts that differ as functions.
"""
from .walk import paginate
from .async_walk import paginate_async


__all__ = (
    "paginate_async",
    "paginate",
)
