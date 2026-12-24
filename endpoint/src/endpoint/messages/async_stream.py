from __future__ import annotations
from typing import (
    TYPE_CHECKING, 
    Self,
)
from dataclasses import replace

from endpoint.errors import TransportError

from .lines import LineReader

if TYPE_CHECKING:
    from collections.abc import (
        AsyncIterable,
        AsyncIterator,
        Awaitable,
        Callable,
    )
    from types import TracebackType
    from .response import Response


__all__ = (
    "AsyncStream",
)


class AsyncStream:
    """A response body read in chunks, awaiting each one.

    Attributes
    ----------
    response : `Response`
        The status and headers. Its `content` is empty.
    closed : `bool`
        Whether the connection has been released.

    Notes
    -----
    Use the ``async with`` form. Breaking out of a bare ``async for``
    over the chunks leaves the connection open until the stream is closed
    or collected. Leaving `iter_lines` early closes it.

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
        self._failure: Exception | None = None

    async def __aiter__(self) -> AsyncIterator[bytes]:
        """Yield each chunk, closing the response after the last."""
        if self._failure is not None:
            raise self._failure
        try:
            async for chunk in self._chunks:
                yield chunk
        except GeneratorExit:
            # A break: what is left can still be read.
            raise
        except Exception as exc:
            # The source is finished now: without this, the next read is empty.
            self._failure = exc
            await self.close()
            raise
        except BaseException:
            # Not kept: raised again, it would look like a new cancellation.
            self._failure = TransportError(
                "the stream was interrupted before the body ended",
            )
            await self.close()
            raise
        await self.close()

    async def iter_lines(self) -> AsyncIterator[str]:
        """Yield the body as lines of text, each without its ending.

        Reads newline-delimited JSON and server-sent events as they
        arrive. An empty line is yielded too, since one ends an event.

        Leaving ``async for line in stream.iter_lines()`` early closes the
        stream, so do not count on reading the rest: a later read may raise,
        or return only part of it or nothing. It closes soon after the
        ``break``, once the event loop has run, not at the ``break`` itself.
        An iterator kept in a variable closes it only when the iterator
        itself is closed or collected.

        Raises
        ------
        `ResponseDecodingError`
            If the body is not valid in the charset it names, or in UTF-8
            where it names none.
        """
        try:
            lines = LineReader(self.response.charset)
            async for chunk in self:
                for line in lines.feed(chunk):
                    yield line
            for line in lines.feed(b"", final=True):
                yield line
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
