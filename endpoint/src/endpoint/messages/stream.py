"""Holds a response whose body is read as it arrives.

An operation annotated `Stream` or `AsyncStream` returns one with its
status already accepted and its body unread. The caller owns it from
then on: reading to the end closes it, and so does leaving its ``with``
block early.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Self
from dataclasses import replace

from endpoint.errors import TransportError

from .lines import LineReader

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from types import TracebackType
    from .response import Response


__all__ = (
    "Stream",
)


class Stream:
    """A response body read in chunks, blocking for each one.

    Attributes
    ----------
    response : `Response`
        The status and headers. Its `content` is empty.
    closed : `bool`
        Whether the connection has been released.

    Notes
    -----
    Use the ``with`` form. Breaking out of a bare ``for`` over the chunks
    leaves the connection open until the stream is closed or collected.
    Leaving `iter_lines` early closes it.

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
        self._failure: Exception | None = None

    def __iter__(self) -> Iterator[bytes]:
        """Yield each chunk, closing the response after the last."""
        if self._failure is not None:
            raise self._failure
        try:
            # Not ``yield from``, which closes the source on a break.
            for chunk in self._chunks:
                yield chunk
        except GeneratorExit:
            # A break: what is left can still be read.
            raise
        except Exception as exc:
            # The source is finished now: without this, the next read is empty.
            self._failure = exc
            self.close()
            raise
        except BaseException:
            # Not kept: raised again, it would look like a new interrupt.
            self._failure = TransportError(
                "the stream was interrupted before the body ended",
            )
            self.close()
            raise
        self.close()

    def iter_lines(self) -> Iterator[str]:
        """Yield the body as lines of text, each without its ending.

        Reads newline-delimited JSON and server-sent events as they
        arrive. An empty line is yielded too, since one ends an event.

        Leaving ``for line in stream.iter_lines()`` early closes the
        stream, so do not count on reading the rest: a later read may raise,
        or return only part of it or nothing. An iterator kept in a variable
        closes it only when the iterator itself is closed or collected.

        Raises
        ------
        `ResponseDecodingError`
            If the body is not valid in the charset it names, or in UTF-8
            where it names none.
        """
        try:
            lines = LineReader(self.response.charset)
            for chunk in self:
                for line in lines.feed(chunk):
                    yield line
            for line in lines.feed(b"", final=True):
                yield line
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
