from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    TypedDict,
)
from dataclasses import dataclass, field
import json

if TYPE_CHECKING:
    from typing import Any
    from datetime import datetime


__all__ = (
    "StoredResponse",
    "ScrydexResponse",
)


class Envelope(TypedDict, total=False):
    """API response body with pagination fields on collection pages.

    Attributes
    ----------
    page : `int`
        Which page of the collection this body is, counting from 1.
    page_size : `int`
        The number of records a full page holds.
    count : `int`
        The number of records on this page.
    data : `Any`
        A single record or a list of records.
    """

    page:        int
    page_size:   int
    count:       int
    total_count: int
    data:        Any


@dataclass(frozen=True, slots=True)
class StoredResponse:
    """One response body as storage holds it, keyed by its request.

    Attributes
    ----------
    request_key : `str`
        The path and canonical query the body answers for.
    path : `str`
        The API path requested.
    params : `str`
        The canonical query string sent with it.
    api_version : `str`
        The API version segment the path carried.
    body : `str`
        The raw response text.
    fetched_at : `datetime`
        When the body was first received.
    """
    request_key: str
    path:        str
    params:      str
    api_version: str
    body:        str
    fetched_at:  datetime


@dataclass(frozen=True, slots=True)
class ScrydexResponse:
    """A successful API response, plus what storage needs to key it.

    Attributes
    ----------
    path : `str`
        The API path requested.
    params : `str`
        The canonical query string sent with it.
    body : `str`
        The raw response text.
    fetched_at : `datetime`
        When the response was first received, including on replay.

    Raises
    ------
    `json.JSONDecodeError`
        If the response body is invalid JSON.
    """

    path:       str
    params:     str
    body:       str
    fetched_at: datetime
    # The raw body already represents the payload in repr and equality.
    _envelope: Envelope = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        """Decode the body once, when the response is created."""
        object.__setattr__(self, "_envelope", json.loads(self.body))

    @property
    def data(self) -> Any:
        """Return the payload under the ``data`` key."""
        return self._envelope["data"]

    def stamp(
        self,
        record: dict[str, Any],
        *nested: str,
    ) -> dict[str, Any]:
        """Copy a record with the original fetch time as an ISO string.

        Parameters
        ----------
        *nested : `str`
            Keys whose record values receive the same timestamp.

        Raises
        ------
        `KeyError`
            If a key named in `nested` is missing.
        """
        stamped = {**record, "fetched_at": self.fetched_at.isoformat()}
        for key in nested:
            stamped[key] = self.stamp(stamped[key])
        return stamped

    @property
    def total_count(self) -> int:
        """Return the total record count from a collection page.

        Raises
        ------
        `KeyError`
            If the body has no total count, as on a single-record read.
        """
        return self._envelope["total_count"]

    @property
    def request_key(self) -> str:
        """Return the path with the canonical query if present."""
        return f"{self.path}?{self.params}" if self.params else self.path

    @classmethod
    def from_stored(cls, stored: StoredResponse) -> ScrydexResponse:
        """Replay a stored response with its original fetch time."""
        return cls(
            path       = stored.path,
            params     = stored.params,
            body       = stored.body,
            fetched_at = stored.fetched_at,
        )

    def to_stored(self, api_version: str) -> StoredResponse:
        """Return this response in the shape storage holds.

        Parameters
        ----------
        api_version : `str`
            The API version segment the path carried.
        """
        return StoredResponse(
            request_key = self.request_key,
            path        = self.path,
            params      = self.params,
            api_version = api_version,
            body        = self.body,
            fetched_at  = self.fetched_at,
        )