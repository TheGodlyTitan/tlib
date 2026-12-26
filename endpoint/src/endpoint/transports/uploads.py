"""Reads a request body that is sent a chunk at a time."""
from __future__ import annotations
from typing import TYPE_CHECKING, cast
from collections.abc import AsyncIterable
from functools import partial
from os import SEEK_END

from endpoint.errors import RequestEncodingError

from .expiry import check_expiry

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator
    from typing import Any
    from endpoint.messages import Request


__all__ = (
    "read_upload_async",
    "upload_length",
    "read_upload",
)


CHUNK_SIZE = 65_536
"""Bytes read from a file at a time."""


def upload_length(content: Any) -> int | None:
    """Return the bytes left in a file, or `None` if it cannot tell."""
    try:
        start = content.tell()
        content.seek(0, SEEK_END)
        end = content.tell()
        content.seek(start)
    except (AttributeError, OSError, ValueError):
        return None
    return cast("int", end - start)


def read_upload(request: Request) -> Iterator[bytes]:
    """Return the chunks of a request's body, the deadline checked at each.

    Raises
    ------
    `RequestEncodingError`
        If the body must be awaited, or, as it is read, a chunk is not
        `bytes`.
    `EndpointTimeoutError`
        As it is read, if the deadline passes.
    """
    content: Any = request.content
    if isinstance(content, AsyncIterable):
        raise RequestEncodingError(
            f"the body of {request} is read with `async for`, which a "
            f"blocking client cannot do; pass a file or a plain iterator",
        )
    if hasattr(content, "read"):
        content = iter(partial(content.read, CHUNK_SIZE), b"")
    return (check_chunk(request, chunk) for chunk in content)


async def read_upload_async(request: Request) -> AsyncIterator[bytes]:
    """Yield what `read_upload` does, from an async iterable too.

    A file or a plain iterator is read on the event loop.
    """
    if isinstance(request.content, AsyncIterable):
        async for chunk in request.content:
            yield check_chunk(request, chunk)
    else:
        for chunk in read_upload(request):
            yield chunk


def check_chunk(request: Request, chunk: object) -> bytes:
    """Return one chunk, if it is bytes and the deadline has not passed."""
    check_expiry(request)
    if not isinstance(chunk, (bytes, bytearray, memoryview)):
        raise RequestEncodingError(
            f"the body of {request} gave {type(chunk).__name__}, not bytes; "
            f"open a file in binary mode",
        )
    return bytes(chunk)
