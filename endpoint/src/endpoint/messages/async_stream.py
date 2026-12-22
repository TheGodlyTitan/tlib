from __future__ import annotations
from typing import TYPE_CHECKING, Self
from dataclasses import replace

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
