"""The return type of every search, read once and streamed."""
from __future__ import annotations
from typing import TYPE_CHECKING
from enum import StrEnum

if TYPE_CHECKING:
    from collections.abc import (
        MutableMapping,
        AsyncIterator,
    )
    from datetime import datetime
    from typing import (
        Never,
        Any,
    )


__all__ = (
    "SearchResults",
    "Source",
)


class Source(StrEnum):
    """Which of the two renderers answered a search."""

    API   = "api"
    LOCAL = "local"


class SearchResults[ModelT]:
    """The matches of one search, in three ways of reading them.

    Read once: pages are requested as they are pulled, so the underlying
    walk is a single pass and a second read of a consumed
    `SearchResults` yields nothing rather than paying for the pages
    again. A `break` or a `first` is therefore the brake on an expensive
    query.

    `as_of`, `complete` and `total_count` are filled in by the walk, so
    they answer for what has been read rather than for what the query
    might match, and they answer for nothing before the first pull.

    Parameters
    ----------
    walk : `AsyncIterator[ModelT]`
        The walk this wraps. Not started until it is read.
    source : `Source` | `None`
        Which renderer answered, where the caller chose. `None` where
        the choice is the SDK's and has not been made yet, routing being
        a read of the database that the search itself cannot await; the
        walk publishes it through `meta` instead.
    meta : `MutableMapping[str, Any]` | `None`
        The mapping the walk publishes its provenance into, which the
        three properties below read. The caller of the walk owns it, and
        a `SearchResults` built without one reports nothing but
        `source`.

    Examples
    --------
    ```
    async for card in results: ...
    cards = await results.to_list()
    card  = await results.first()
    ```
    """

    __slots__ = ("_walk", "_read", "_source", "_meta")

    def __init__(
        self,
        walk:   AsyncIterator[ModelT],
        *,
        source: Source | None = Source.API,
        meta:   MutableMapping[str, Any] | None = None,
    ) -> None:
        self._walk   = walk
        self._read   = False
        self._source = source
        self._meta: MutableMapping[str, Any] = {} if meta is None else meta

    @property
    def source(self) -> Source | None:
        """Which renderer answered: the API, or the database.

        `None` only under ``local=None``, and only until the walk
        starts.
        """
        return self._meta.get("source", self._source)

    @property
    def as_of(self) -> datetime | None:
        """The moment the matches read so far are current to.

        The first page's `fetched_at` on an API walk, and the newest
        among the rows yielded on a local one. `None` before the first
        pull.
        """
        return self._meta.get("as_of")

    @property
    def complete(self) -> bool:
        """Whether the source can be trusted exhaustive for this query.

        `True` for an API walk read to its end, and for a local answer a
        coverage row vouched for. `False` for a walk cut short by a
        limit or a `break`, and for any local search over rows nothing
        vouches for.
        """
        return bool(self._meta.get("complete", False))

    @property
    def total_count(self) -> int | None:
        """The API's own count of the matches, from the first page.

        `None` before the first pull, and `None` on a local search,
        where counting the matches would be a second scan over them.
        """
        return self._meta.get("total_count")

    def __aiter__(self) -> AsyncIterator[ModelT]:
        """Yield each match, pulling and paying for pages as it goes."""
        if self._read:
            return nothing()
        self._read = True
        return self._walk

    async def to_list(self) -> list[ModelT]:
        """Return every match, collected.

        Returns
        -------
        `list[ModelT]`
            The matches in the order they arrived, every page of them
            paid for. Empty if nothing matched or the results were
            already read.
        """
        return [item async for item in self]

    async def first(self) -> ModelT | None:
        """Return the first match, buying no further page.

        Returns
        -------
        `ModelT` | `None`
            The first match, or `None` if nothing matched or the results
            were already read.
        """
        source = self.__aiter__()
        async for item in source:
            # Closing is what stops the walk where it suspended, rather
            # than leaving a generator holding an unfinished page.
            aclose = getattr(source, "aclose", None)
            if aclose is not None:
                await aclose()
            return item
        return None


async def nothing() -> AsyncIterator[Never]:
    """Yield nothing, standing in for a consumed walk."""
    return
    yield
