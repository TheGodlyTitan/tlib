from __future__ import annotations
from typing import TYPE_CHECKING, Self
from dataclasses import dataclass, field
import json

from scrydex.errors import APIError

from .envelope import Envelope
from .request import request_key
from .stored_response import StoredResponse

if TYPE_CHECKING:
    from typing import Any
    from datetime import datetime


__all__ = (
    "ScrydexResponse",
)


@dataclass(frozen=True, slots=True)
class ScrydexResponse:
    """A successful answer, plus what storage needs to key it.

    Attributes
    ----------
    params : `str`
        The encoded query sent with `path`.
    body : `str`
        The raw response text.
    fetched_at : `datetime`
        When the answer was first received, including on replay.

    Raises
    ------
    `APIError`
        If the body is not JSON holding a ``data`` key.
    """

    path:       str
    params:     str
    body:       str = field(repr=False)
    fetched_at: datetime
    _envelope:  Envelope = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        try:
            # Pydantic's own parser refuses text that `json` reads, and one
            # bad record would then lose the page.
            envelope = Envelope.model_validate(json.loads(self.body))
        except (ValueError, RecursionError) as exc:
            raise APIError(
                f"GET {self.path} -> 200: the body is not a Scrydex answer",
                200,
            ) from exc
        object.__setattr__(self, "_envelope", envelope)

    @property
    def data(self) -> Any:
        """The record, or the list of records on one page."""
        return self._envelope.data

    @property
    def total_count(self) -> int | None:
        """Records in the whole collection, or `None` for one record."""
        return self._envelope.total_count

    @property
    def request_key(self) -> str:
        """The key the answer is stored under."""
        return request_key(self.path, self.params)

    def stamp(self, record: dict[str, Any], *nested: str) -> dict[str, Any]:
        """Return a copy of `record` carrying when it was fetched.

        Parameters
        ----------
        *nested : `str`
            Keys whose own records receive the same time.

        Raises
        ------
        `KeyError`
            If the record lacks a key named in `nested`.
        """
        stamped = {**record, "fetched_at": self.fetched_at.isoformat()}
        for key in nested:
            stamped[key] = self.stamp(stamped[key])
        return stamped

    @classmethod
    def from_stored(cls, stored: StoredResponse) -> Self:
        """Return a stored answer with its original fetch time."""
        return cls(
            path       = stored.path,
            params     = stored.params,
            body       = stored.body,
            fetched_at = stored.fetched_at,
        )

    def to_stored(self, api_version: str) -> StoredResponse:
        """Return this answer in the shape storage holds."""
        return StoredResponse(
            request_key = self.request_key,
            path        = self.path,
            params      = self.params,
            api_version = api_version,
            body        = self.body,
            fetched_at  = self.fetched_at,
        )
