"""Holds the response an operation processes.

A response carries the status, the headers and the body bytes, and
decodes on demand. It exposes the transport's own response object under
`raw`: hiding it would cost every escape hatch and buy nothing.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from email.utils import parsedate_to_datetime
from dataclasses import dataclass, field
from urllib.parse import urljoin
from datetime import datetime, UTC
from math import isfinite
import json
import re

from endpoint.errors import ResponseDecodingError

from .media import bare_media, read_charset
from .text import decode_text
from .headers import Headers

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any
    from .request import Request


__all__ = (
    "EMPTY_STATUSES",
    "read_relations",
    "read_http_date",
    "LINK_PATTERN",
    "LINK_PARAMETER",
    "Response",
)


EMPTY_STATUSES: frozenset[int] = frozenset({204, 205, 304})
"""Statuses whose responses carry no body by definition."""

LINK_PATTERN = re.compile(
    r'<([^>]*)(?:>((?:=\s*"(?:[^"\\]|\\.)*"|[^<])*)|$)',
)
"""Matches one entry of a ``Link`` header: its URL, then its parameters.

A ``<`` inside a quoted value does not start the next entry.
"""

LINK_PARAMETER = re.compile(
    r';\s*([^\s=;,"]+)\s*=\s*(?:"((?:[^"\\]|\\.)*)"|([^\s;,"]*))',
)
"""Matches one ``; name=value`` of an entry, its value quoted or bare."""


@dataclass(frozen=True, slots=True)
class Response:
    """One HTTP response, with its body held as bytes.

    Attributes
    ----------
    headers : `Mapping[str, str]`
        Response headers. A lookup ignores case, and iterating yields
        lowercase names.
    raw : `Any`
        The transport's own response object. `None` where no transport
        produced one, as in a cache hit or a constructed fixture.
    elapsed : `float` | `None`
        Seconds the request took. `None` where the transport reports no
        timing.
    cacheable : `bool`
        Whether a cache may keep this response. A transport sets False where
        it sent a cookie or another credential the request does not name,
        since the cache key cannot tell two such callers apart.

    Notes
    -----
    Headers and body are left out of the `repr`, since each may hold a
    credential.
    """

    status_code: int
    headers:     Mapping[str, str]  = field(default_factory=dict, repr=False)
    content:     bytes              = field(default=b"", repr=False)
    request:     Request | None     = None
    raw:         Any                = None
    elapsed:     float | None       = None
    cacheable:   bool               = True

    # Set by the engine on a rejected response, which knows the codecs.
    _decode: Callable[[Response], Any] | None = field(
        default = None,
        repr    = False,
        compare = False,
    )

    def __post_init__(self) -> None:
        object.__setattr__(self, "headers", Headers(self.headers))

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
        return bare_media(header) or None

    @property
    def charset(self) -> str | None:
        """Return the charset ``Content-Type`` names, or `None`."""
        return read_charset(self.headers.get("content-type", ""))

    @property
    def etag(self) -> str | None:
        """Return the validator to send as ``If-None-Match``, or `None`."""
        return self.headers.get("etag")

    @property
    def retry_after(self) -> float | None:
        """Return the ``Retry-After`` delay in seconds, or `None`.

        `None` where the header is absent, negative or unreadable. A date
        is measured from the response's own ``Date``, so a wrong local
        clock does not matter, and from now without one. A date already
        past gives 0.
        """
        written = self.headers.get("retry-after", "")
        try:
            seconds = float(written)
        except ValueError:
            until = read_http_date(written)
            if until is None:
                return None
            sent = read_http_date(self.headers.get("date", ""))
            wait = until - (sent or datetime.now(UTC))
            return max(0.0, wait.total_seconds())
        return seconds if isfinite(seconds) and seconds >= 0 else None

    @property
    def links(self) -> dict[str, str]:
        """Return the ``Link`` header's URLs, keyed by relation.

        A relative URL is resolved against the request's own, and one that
        is not a URL is left out. Relations are in lowercase.
        """
        base  = self.request.url if self.request is not None else ""
        found: dict[str, str] = {}
        for match in LINK_PATTERN.finditer(self.headers.get("link", "")):
            url, parameters = match.groups()
            try:
                resolved = urljoin(base, url)
            except ValueError:
                continue
            for relation in read_relations(parameters or ""):
                found.setdefault(relation, resolved)
        return found

    def text(self, encoding: str | None = None) -> str:
        """Return the body decoded as text.

        Parameters
        ----------
        encoding
            The charset to read with. `None` uses the one the response
            names, then UTF-8. A byte order mark before UTF-8 text is
            dropped.

        Raises
        ------
        `ResponseDecodingError`
            If the body is not valid under that charset.
        """
        return decode_text(self.content, encoding or self.charset)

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
        except (ValueError, RecursionError) as exc:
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

    @property
    def error_body(self) -> Any:
        """Return a rejected response's decoded body, or `None`.

        Read as JSON, then through the client's codecs. `None` where
        neither works. A response the client did not reject is read as
        JSON alone.
        """
        if self._decode is None:
            return self.json_or_none()
        return self._decode(self)

    def __str__(self) -> str:
        return f"<Response {self.status_code} {len(self.content)}b>"


def read_relations(parameters: str) -> list[str]:
    """Return the relations one ``Link`` entry's parameters name.

    The first ``rel`` with a value counts, in lowercase.
    """
    for name, quoted, bare in LINK_PARAMETER.findall(parameters):
        if name.lower() == "rel" and (quoted or bare):
            relations: str = quoted or bare
            return relations.lower().split()
    return []


def read_http_date(value: str) -> datetime | None:
    """Return an HTTP date header's moment, or `None` if it is not one."""
    try:
        moment = parsedate_to_datetime(value)
    except (ValueError, OverflowError):
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)
