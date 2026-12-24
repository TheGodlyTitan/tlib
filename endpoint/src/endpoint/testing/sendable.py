"""Refuses a request no real transport could write, as HTTP/1.1 has it."""
from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urlencode
import re

from endpoint.errors import RequestValidationError
from endpoint.messages import Headers

if TYPE_CHECKING:
    from endpoint.messages import Request


__all__ = (
    "check_sendable",
)


HEADER_NAME = re.compile(r"[-!#$%&'*+.^_`|~0-9A-Za-z]+")
"""What a header may be named."""

HEADER_VALUE = re.compile(r"(?:[^\x00\s]+(?:[ \t]+[^\x00\s]+)*)?", re.ASCII)
"""What a header may hold: no line break, and no space at either end."""

CONTENT_LENGTH = re.compile(r"[0-9]{1,20}")
"""What a ``Content-Length`` may say."""


def check_sendable(request: Request) -> None:
    """Raise for a request a real transport could not write.

    Raises
    ------
    `RequestValidationError`
        If its URL, query or a header cannot be sent. A header's value is
        left out, since it may be a credential.
    """
    import httpx2

    # A fragment is dropped where there are parameters to add.
    url = request.url.partition("#")[0] if request.params else request.url
    # HTTPX reads the URL as it will to send it, so no rule of it is repeated.
    try:
        host = httpx2.URL(url).host
        urlencode(request.params)
    except (ValueError, httpx2.InvalidURL):
        raise RequestValidationError(
            f"{request.method} request is not sendable: its URL or port is "
            f"not valid, or it holds text UTF-8 cannot write",
        ) from None
    if not host:
        raise RequestValidationError(f"{request} is not sendable: no host")
    for name, value in request.headers.items():
        if not (
            HEADER_NAME.fullmatch(name)
            and value.isascii()
            and HEADER_VALUE.fullmatch(value)
        ):
            raise RequestValidationError(
                f"{request} is not sendable: header {name!r} is not valid "
                f"HTTP; check for a line break, a space at either end or a "
                f"character outside ASCII",
            )
    if not length_fits(request):
        raise RequestValidationError(
            f"{request} is not sendable: its body does not match its "
            f"Content-Length header",
        )


def length_fits(request: Request) -> bool:
    """Return whether a ``Content-Length`` given by hand can be sent."""
    headers = Headers(request.headers)
    length  = headers.get("content-length")
    if length is None:
        return True
    # One length may be repeated, separated by commas.
    values = {part.strip(" \t") for part in length.split(",")}
    value  = values.pop()
    if values or not CONTENT_LENGTH.fullmatch(value):
        return False
    # Only a body of known size can disagree, and a chunked one is not counted.
    content = request.content
    if (
        request.files is not None
        or "transfer-encoding" in headers
        or not isinstance(content, (bytes, type(None)))
    ):
        return True
    return int(value) == len(content or b"")
