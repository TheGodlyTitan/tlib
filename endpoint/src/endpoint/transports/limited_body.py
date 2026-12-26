"""Reads a blocking HTTPX response no longer than its call's deadline.

Imported only as a body is read, since it needs `httpx2` to define a class.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import httpx2

from .expiry import check_expiry

if TYPE_CHECKING:
    from collections.abc import Iterator
    from endpoint.messages import Request


__all__ = (
    "LimitedBody",
    "read_limited",
)


class LimitedBody(httpx2.SyncByteStream):
    """A response body that checks the deadline as each part arrives."""

    def __init__(
        self,
        stream:  httpx2.SyncByteStream,
        request: Request,
    ) -> None:
        self.stream  = stream
        self.request = request

    def __iter__(self) -> Iterator[bytes]:
        for chunk in self.stream:
            check_expiry(self.request)
            yield chunk

    def close(self) -> None:
        """Close the body this one reads."""
        self.stream.close()


def read_limited(raw: httpx2.Response, request: Request) -> None:
    """Read the body of `raw`, closing it if the deadline passes first."""
    stream = raw.stream
    assert isinstance(stream, httpx2.SyncByteStream)
    raw.stream = LimitedBody(stream, request)
    try:
        raw.read()
    except BaseException:
        raw.close()
        raise
    finally:
        # HTTPX keeps the time a response took on its own stream.
        raw.stream = stream
