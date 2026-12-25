from __future__ import annotations
from typing import TYPE_CHECKING

from .search_progress import SearchProgress
from .source import Source

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from datetime import datetime
    from typing import Never


__all__ = (
    "SearchResults",
)


class SearchResults[ModelT]:
    """The matches of one search, read once and streamed.

    Pages are requested as they are pulled, so a `break` or `first` stops the
    spending, and a second read yields nothing.

    Parameters
    ----------
    walk : `AsyncIterator[ModelT]`
        The walk this wraps. Not started until it is read.
    source : `Source` | `None`
        What answers. `None` where the walk decides and publishes it through
        `progress`.
    progress : `SearchProgress` | `None`
        What the walk publishes into.

    Examples
    --------
    ```
    async for card in results: ...
    cards = await results.to_list()
    card  = await results.first()
    ```
    """

    __slots__ = ("_walk", "_read", "_source", "_progress")

    def __init__(
        self,
        walk:     AsyncIterator[ModelT],
        *,
        source:   Source | None         = Source.API,
        progress: SearchProgress | None = None,
    ) -> None:
        self._walk     = walk
        self._read     = False
        self._source   = source
        self._progress = progress or SearchProgress()

    @property
    def source(self) -> Source | None:
        """What answered: the API, or the database.

        `None` only under ``local=None``, until the walk starts.
        """
        return self._progress.source or self._source

    @property
    def as_of(self) -> datetime | None:
        """When the matches read so far are current to.

        The first page's `fetched_at` on an API walk, and the newest among the
        rows yielded on a local one. `None` before the first pull.
        """
        return self._progress.as_of

    @property
    def complete(self) -> bool:
        """Whether every match was handed out by a source that holds them all.

        `False` for a walk cut short by a limit or a `break`, and for a local
        search that no coverage row vouches for.
        """
        return self._progress.complete

    @property
    def total_count(self) -> int | None:
        """The API's count of the matches, from the first page.

        `None` before the first pull and on a local search.
        """
        return self._progress.total_count

    def __aiter__(self) -> AsyncIterator[ModelT]:
        """Yield each match, pulling and paying for pages as it goes."""
        if self._read:
            return nothing()
        self._read = True
        return self._walk

    async def to_list(self) -> list[ModelT]:
        """Return every match, or nothing if the results were already read."""
        return [item async for item in self]

    async def first(self) -> ModelT | None:
        """Return the first match, buying no further page.

        `None` if nothing matched or the results were already read.
        """
        source = self.__aiter__()
        async for item in source:
            # Closing stops the walk where it suspended.
            aclose = getattr(source, "aclose", None)
            if aclose is not None:
                await aclose()
            return item
        return None


async def nothing() -> AsyncIterator[Never]:
    """Yield nothing, standing in for a consumed walk."""
    return
    yield
