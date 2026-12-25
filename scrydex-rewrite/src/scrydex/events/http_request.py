"""Reading one small HTTP request from a peer that may not be friendly."""
from __future__ import annotations
from typing import TYPE_CHECKING, Self
from dataclasses import dataclass
from http import HTTPStatus
import asyncio

if TYPE_CHECKING:
    from collections.abc import Mapping


__all__ = (
    "HTTPRequest",
    "RequestRefused",
    "MAX_HEAD_BYTES",
)


MAX_HEAD_BYTES = 16 * 1024
"""The most bytes read before the end of the headers. The reader must be made
with this as its limit."""

MAX_BODY_BYTES = 64 * 1024
"""The largest body read. A delivery is an ID, a name and a list of IDs."""


class RequestRefused(Exception):
    """A request to answer with a status and nothing more."""

    def __init__(self, status: HTTPStatus, reason: str) -> None:
        super().__init__(reason)
        self.status = status


@dataclass(frozen=True, slots=True)
class HTTPRequest:
    """The head of a request, its body still unread.

    Attributes
    ----------
    path : `str`
        The path without its query.
    headers : `Mapping[str, str]`
        Values by name in lower case.
    """

    method:  str
    path:    str
    headers: Mapping[str, str]

    @classmethod
    async def read(cls, reader: asyncio.StreamReader) -> Self:
        """Read as far as the end of the headers.

        Raises
        ------
        `RequestRefused`
            If they are too long, or the first line is not HTTP.
        """
        try:
            head = await reader.readuntil(b"\r\n\r\n")
        except asyncio.LimitOverrunError:
            raise RequestRefused(
                HTTPStatus.REQUEST_HEADER_FIELDS_TOO_LARGE,
                "the headers are too long",
            ) from None

        first, *lines = head.decode("latin-1").rstrip("\r\n").split("\r\n")
        words = first.split()
        if len(words) != 3:
            raise RequestRefused(HTTPStatus.BAD_REQUEST, "not an HTTP request")

        fields  = (line.partition(":") for line in lines)
        headers = {
            name.strip().lower(): value.strip() for name, _, value in fields
        }
        return cls(words[0], words[1].partition("?")[0], headers)

    async def read_body(self, reader: asyncio.StreamReader) -> bytes:
        """Read the body.

        Raises
        ------
        `RequestRefused`
            If the length is missing, is not a length, or is too much.
        """
        length = self.headers.get("content-length")
        if length is None:
            raise RequestRefused(
                HTTPStatus.LENGTH_REQUIRED, "no Content-Length",
            )
        if not (length.isascii() and length.isdigit()):
            raise RequestRefused(
                HTTPStatus.BAD_REQUEST, "Content-Length is not a length",
            )
        # The digits are counted first: `int` refuses a very long number.
        if len(length) > 10 or int(length) > MAX_BODY_BYTES:
            raise RequestRefused(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "the body is too long",
            )
        return await reader.readexactly(int(length))
