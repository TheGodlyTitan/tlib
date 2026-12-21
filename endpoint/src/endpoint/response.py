"""Holds the response an operation processes.

A response carries the status, the headers and the body bytes, and
decodes on demand. It exposes the transport's own response object under
`raw`: hiding it would cost every escape hatch and buy nothing.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field
import json

from .errors import ResponseDecodingError

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any

    from .request import Request


__all__ = (
    "EMPTY_STATUSES",
    "Response",
)


EMPTY_STATUSES: frozenset[int] = frozenset({204, 205, 304})
"""Statuses whose responses carry no body by definition."""


@dataclass(frozen=True, slots=True)
class Response:
    """One HTTP response, with its body held as bytes.

    Attributes
    ----------
    headers : `Mapping[str, str]`
        Response headers with lowercase keys, so a lookup does not depend
        on the casing a server chose.
    raw : `Any`
        The transport's own response object. `None` where no transport
        produced one, as in a cache hit or a constructed fixture.
    elapsed : `float` | `None`
        Seconds the request took. `None` where the transport reports no
        timing.
    """

    status_code: int
    headers:     Mapping[str, str]  = field(default_factory=dict)
    content:     bytes              = b""
    request:     Request | None     = None
    raw:         Any                = None
    elapsed:     float | None       = None

    @property
    def is_success(self) -> bool:
        """Return whether the status is in the 2xx range."""
        return 200 <= self.status_code < 300

    @property
    def is_empty(self) -> bool:
        """Return whether this response carries no body."""
        return self.status_code in EMPTY_STATUSES or not self.content

    @property
    def media_type(self) -> str | None:
        """Return the ``Content-Type`` without its parameters, or `None`."""
        header = self.headers.get("content-type")
        if header is None:
            return None
        return header.split(";")[0].strip().lower()

    def text(self, encoding: str = "utf-8") -> str:
        """Return the body decoded as text.

        Raises
        ------
        `ResponseDecodingError`
            If the body is not valid under `encoding`.
        """
        try:
            return self.content.decode(encoding)
        except UnicodeDecodeError as exc:
            raise ResponseDecodingError(
                f"response body is not valid {encoding}",
            ) from exc

    def json(self) -> Any:
        """Return the body parsed as JSON.

        Returns
        -------
        `Any`
            The parsed value, or `None` where the response carries no
            body at all.

        Raises
        ------
        `ResponseDecodingError`
            If the body is not valid JSON.
        """
        if self.is_empty:
            return None

        try:
            return json.loads(self.content)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ResponseDecodingError(
                f"response body is not valid JSON: {exc}",
            ) from exc

    def json_or_none(self) -> Any:
        """Return the body parsed as JSON, or `None` if it does not parse.

        Used where a body is informational rather than contractual, such
        as an error payload whose schema the framework cannot assume.
        """
        try:
            return self.json()
        except ResponseDecodingError:
            return None

    def __str__(self) -> str:
        return f"<Response {self.status_code} {len(self.content)}b>"
