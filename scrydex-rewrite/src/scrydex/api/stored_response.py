from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from datetime import datetime


__all__ = (
    "StoredResponse",
)


@dataclass(frozen=True, slots=True)
class StoredResponse:
    """One response body as storage holds it, keyed by its request.

    Attributes
    ----------
    request_key : `str`
        The path and encoded query the body answers for.
    params : `str`
        The encoded query sent with `path`.
    api_version : `str`
        The API version segment the path carried.
    fetched_at : `datetime`
        When the body was first received.
    """

    request_key: str
    path:        str
    params:      str
    api_version: str
    body:        str
    fetched_at:  datetime
