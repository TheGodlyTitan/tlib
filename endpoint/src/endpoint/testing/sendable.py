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
    # HTTP/1.1 takes one of each, however its name is written.
    names = [name.lower() for name in request.headers]
    for single in ("host", "transfer-encoding"):
        if names.count(single) > 1:
            raise RequestValidationError(
                f"{request} is not sendable: it names {single!r} twice",
            )
    coding = Headers(request.headers).get("transfer-encoding", "chunked")
    if coding.lower() != "chunked":
        raise RequestValidationError(
            f"{request} is not sendable: its Transfer-Encoding header may "
            f"only be chunked",
        )
    if not length_fits(request):
        raise RequestValidationError(
            f"{request} is not sendable: its body does not match its "
            f"Content-Length header",
        )


def length_fits(request: Request) -> bool:
    """Return whether a ``Content-Length`` given by hand can be sent."""
    given: list[str]      = []
    other: dict[str, str] = {}
    for name, value in request.headers.items():
        if name.lower() == "content-length":
            given.append(value)
        else:
            other[name] = value
    if not given:
        return True
    # One length may be repeated, by commas or by another spelling.
    values = {part.strip(" \t") for part in ",".join(given).split(",")}
    value  = values.pop()
    if values or not CONTENT_LENGTH.fullmatch(value):
        return False
    # A chunked body is not counted.
    if any(name.lower() == "transfer-encoding" for name in other):
        return True
    # HTTPX sends `content` where there is both.
    content = request.content
    if content is None and request.files:
        size = multipart_length(request, other)
        return size is None or int(value) == int(size)
    # Only a body of known size can disagree.
    if not isinstance(content, (bytes, type(None))):
        return True
    return int(value) == len(content or b"")


def multipart_length(request: Request, headers: dict[str, str]) -> str | None:
    """Return the length HTTPX gives the multipart body, if it can."""
    import httpx2

    # HTTPX seeks to measure a file, so nothing is read.
    built = httpx2.Request(
        request.method,
        "http://h",
        files   = list(request.files or ()),
        headers = headers,
    )
    return built.headers.get("content-length")
