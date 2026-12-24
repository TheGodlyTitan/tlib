from __future__ import annotations
from dataclasses import dataclass

from endpoint.messages import QueryStyle

from .location import Location
from .base import Param


__all__ = (
    "Query",
)


@dataclass(frozen=True, slots=True)
class Query(Param):
    """Marks an argument as a query-string parameter.

    Attributes
    ----------
    style : `QueryStyle`
        How a list, tuple or set value is serialised. One inside a
        mapping is always indexed, as in ``name[key][0]``.
    send_none : `bool`
        Whether a `None` value is sent as an empty parameter. False omits
        the parameter entirely, which is what most APIs expect. A `None`
        with `spread` sends nothing either way.
    spread : `bool`
        Whether the value is a model or mapping whose fields are each a
        query parameter of their own. Fields left `None` are omitted.
    """

    style:     QueryStyle = QueryStyle.REPEAT
    send_none: bool       = False
    spread:    bool       = False

    @property
    def location(self) -> Location:
        return Location.QUERY
