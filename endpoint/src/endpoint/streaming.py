"""Holds a response whose body is read as it arrives.

An operation annotated `Stream` or `AsyncStream` returns one with its
status already accepted and its body unread. The caller owns it from
then on: reading to the end closes it, and so does leaving its ``with``
block early.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Self
from dataclasses import replace

if TYPE_CHECKING:
    from collections.abc import (
        AsyncIterable,
        AsyncIterator,
        Awaitable,
        Callable,
        Iterable,
        Iterator,
    )
    from types import TracebackType

    from .response import Response


__all__ = (
    "AsyncStream",
    "Stream",
)


class Stream:
    """A response body read in chunks, blocking for each one.

    Attributes
    ----------
    response : `Response`
        The status and headers. Its `content` is empty.

    Examples
    --------
    .. code-block:: python

        with api.worlds.export("wld_001") as stream:
            for chunk in stream:
                file.write(chunk)
    """

    def __init__(
        self,
        response: Response,
        chunks:   Iterable[bytes],
        closer:   Callable[[], None],
    ) -> None:
        self.response = response
        self.closed   = False
        self._chunks  = chunks
        self._closer  = closer

    def __iter__(self) -> Iterator[bytes]:
        """Yield each chunk, closing the response after the last."""
        try:
            yield from self._chunks
        finally:
            self.close()

    def read(self) -> Response:
        """Return the response with the whole remaining body in it."""
        return replace(self.response, content=b"".join(self))

    def close(self) -> None:
        """Release the connection. Calling it twice is safe."""
        if not self.closed:
            self.closed = True
            self._closer()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type:  type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


class AsyncStream:
    """A response body read in chunks, awaiting each one.

    Attributes
    ----------
    response : `Response`
        The status and headers. Its `content` is empty.

    Notes
    -----
    Use the ``async with`` form. Breaking out of a bare ``async for``
    leaves the connection open until the iterator is collected.

    Examples
    --------
    .. code-block:: python

        async with await api.worlds.export("wld_001") as stream:
            async for chunk in stream:
                file.write(chunk)
    """

    def __init__(
        self,
        response: Response,
        chunks:   AsyncIterable[bytes],
        closer:   Callable[[], Awaitable[None]],
    ) -> None:
        self.response = response
        self.closed   = False
        self._chunks  = chunks
        self._closer  = closer

    async def __aiter__(self) -> AsyncIterator[bytes]:
        """Yield each chunk, closing the response after the last."""
        try:
            async for chunk in self._chunks:
                yield chunk
        finally:
            await self.close()

    async def read(self) -> Response:
        """Return the response with the whole remaining body in it."""
        content = b"".join([chunk async for chunk in self])
        return replace(self.response, content=content)

    async def close(self) -> None:
        """Release the connection. Calling it twice is safe."""
        if not self.closed:
            self.closed = True
            await self._closer()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type:  type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()
