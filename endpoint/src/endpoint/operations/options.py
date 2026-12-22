from __future__ import annotations
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any
    from endpoint.errors import ErrorRule
    from .format import Format
    from .pages import NextPage


__all__ = (
    "OperationOptions",
)


class OperationOptions(TypedDict, total=False):
    """What `operation` accepts after a method and a path."""

    response:   Any
    unwrap:     Callable[[Any], Any] | None
    status:     int | None
    errors:     Mapping[int, ErrorRule]
    auth:       bool | None
    media_type: str | None
    retry:      bool | None
    headers:    Mapping[str, str]
    next_page:  NextPage | None
    page_limit: int
    formats:    tuple[Format[Any], ...]
