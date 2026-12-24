from __future__ import annotations
from typing import TYPE_CHECKING, Protocol, overload

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Coroutine, Callable
    from typing import Any

    from endpoint.messages import Result
    from .format import Format
    from .item_page import ItemPage


__all__ = (
    "AsyncPagedCall",
)


class AsyncPagedCall[**P, T](Protocol):
    """Types an operation read from an async component."""

    def __call__(
        self, *args: P.args, **kwargs: P.kwargs,
    ) -> Coroutine[Any, Any, T]: ...

    def pages(self, *args: P.args, **kwargs: P.kwargs) -> AsyncIterator[T]:
        """Return an iterator over every page, read with ``async for``.

        Raises the same errors as `PagedCall.pages`.
        """
        ...

    def using[FormT](
        self, form: Format[FormT],
    ) -> Callable[P, Coroutine[Any, Any, FormT]]:
        """Return this call answering in one of the operation's `formats`.

        Behaves as `PagedCall.using` does, and is awaited.
        """
        ...

    @overload
    def items[ItemT](
        self: AsyncPagedCall[P, list[ItemT] | None], *args: P.args, **kwargs: P.kwargs,
    ) -> AsyncIterator[ItemT]: ...
    @overload
    def items[ItemT](
        self: AsyncPagedCall[P, Result[list[ItemT] | None]],
        *args: P.args, **kwargs: P.kwargs,
    ) -> AsyncIterator[ItemT]: ...
    @overload
    def items[ItemT](
        self: AsyncPagedCall[P, ItemPage[ItemT] | None],
        *args: P.args, **kwargs: P.kwargs,
    ) -> AsyncIterator[ItemT]: ...
    @overload
    def items[ItemT](
        self: AsyncPagedCall[P, Result[ItemPage[ItemT] | None]],
        *args: P.args, **kwargs: P.kwargs,
    ) -> AsyncIterator[ItemT]: ...
    def items(self, *args: Any, **kwargs: Any) -> AsyncIterator[Any]:
        """Return an iterator over every page's items, for ``async for``.

        Reads and raises the same as `PagedCall.items`.
        """
        ...
