from __future__ import annotations
from typing import TYPE_CHECKING, Protocol, overload

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from typing import Any

    from endpoint.messages import Result
    from .format import Format
    from .item_page import ItemPage


__all__ = (
    "PagedCall",
)


class PagedCall[**P, T](Protocol):
    """Types an operation read from a blocking component."""

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> T: ...

    def pages(self, *args: P.args, **kwargs: P.kwargs) -> Iterator[T]:
        """Return an iterator over every page, this call's first.

        Raises
        ------
        `DefinitionError`
            If the operation declares no `next_page`.
        `PaginationError`
            If `next_page` fails or returns something else, a page names
            one already visited, or the operation's `page_limit` is
            reached.
        """
        ...

    def using[FormT](self, form: Format[FormT]) -> Callable[P, FormT]:
        """Return this call answering in one of the operation's `formats`.

        It takes the same arguments. `unwrap` and `next_page` read the
        operation's own model, so neither applies.

        Raises
        ------
        `DefinitionError`
            If the operation does not list `form`.
        """
        ...

    @overload
    def items[ItemT](
        self: PagedCall[P, list[ItemT] | None], *args: P.args, **kwargs: P.kwargs,
    ) -> Iterator[ItemT]: ...
    @overload
    def items[ItemT](
        self: PagedCall[P, Result[list[ItemT] | None]],
        *args: P.args, **kwargs: P.kwargs,
    ) -> Iterator[ItemT]: ...
    @overload
    def items[ItemT](
        self: PagedCall[P, ItemPage[ItemT] | None], *args: P.args, **kwargs: P.kwargs,
    ) -> Iterator[ItemT]: ...
    @overload
    def items[ItemT](
        self: PagedCall[P, Result[ItemPage[ItemT] | None]],
        *args: P.args, **kwargs: P.kwargs,
    ) -> Iterator[ItemT]: ...
    def items(self, *args: Any, **kwargs: Any) -> Iterator[Any]:
        """Return an iterator over the items of every page.

        A page is a list, or has an `items` attribute. A type checker
        rejects one that is neither, and reading it raises
        `DefinitionError`. Raises the same errors as `pages` too.
        """
        ...
