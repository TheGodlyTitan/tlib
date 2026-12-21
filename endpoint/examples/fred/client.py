"""Holds the FRED client: one set of models over JSON, XML and CSV."""
from __future__ import annotations
from typing import TYPE_CHECKING, Annotated, Any
from datetime import date

from endpoint import (
    MsgspecAdapter,
    ApiKeyAuth,
    namespace,
    operation,
    Namespace,
    OpMethod,
    paginate,
    XMLCodec,
    Client,
    Stream,
    Query,
)

from .errors import FREDError
from .models import FileType, Observations, SeriesList

if TYPE_CHECKING:
    from collections.abc import Iterator


__all__ = (
    "SeriesNamespace",
    "GraphNamespace",
    "FREDCodec",
    "FRED",
)


class FREDCodec(XMLCodec):
    """Reads FRED's XML into the shape its JSON already has.

    XML names each child for one item and JSON names the list, so the
    children are renamed and one set of models serves both.
    """

    PLURALS = {"observation": "observations", "series": "seriess"}

    def __init__(self) -> None:
        super().__init__(lists=self.PLURALS)

    def decode(self, content: bytes, charset: str | None = None) -> Any:
        """Return the document with each child list renamed."""
        value = super().decode(content, charset)
        if not isinstance(value, dict):
            return value
        return {self.PLURALS.get(k, k): item for k, item in value.items()}


class SeriesNamespace(Namespace[SeriesList]):
    """Series, and the values in one."""

    PATH = "/series"

    @operation(OpMethod.GET, "/")
    def retrieve(
        self,
        series_id: Annotated[str, Query()],
        file_type: Annotated[FileType, Query()] = FileType.JSON,
    ) -> SeriesList: ...

    @operation(OpMethod.GET, "/observations")
    def observations(
        self,
        series_id: Annotated[str, Query()],
        start:     Annotated[date | None, Query("observation_start")] = None,
        end:       Annotated[date | None, Query("observation_end")]   = None,
        limit:     Annotated[int, Query()]                            = 100_000,
        offset:    Annotated[int, Query()]                            = 0,
        file_type: Annotated[FileType, Query()]                       = FileType.JSON,
    ) -> Observations: ...

    def pages(
        self, series_id: str, limit: int = 1000,
    ) -> Iterator[Observations]:
        """Yield every page of one series' values."""
        def next_offset(page: Observations) -> int | None:
            following = page.offset + page.limit
            return following if following < page.count else None

        return paginate(
            first = self.observations(series_id, limit=limit),
            token = next_offset,
            fetch = lambda offset: self.observations(
                series_id, limit=limit, offset=offset,
            ),
        )


class GraphNamespace(Namespace[list[dict[str, str]]]):
    """CSV downloads, served by the website and needing no key."""

    PATH = "/graph/fredgraph.csv"
    HOST = "https://fred.stlouisfed.org"
    AUTH = False

    @operation(OpMethod.GET, "/", media_type="application/csv")
    def rows(
        self,
        series_id: Annotated[str, Query("id")],
        start:     Annotated[date | None, Query("cosd")] = None,
    ) -> list[dict[str, str]]: ...

    @operation(OpMethod.GET, "/", media_type="application/csv")
    def download(
        self,
        series_id: Annotated[str, Query("id")],
        start:     Annotated[date | None, Query("cosd")] = None,
    ) -> Stream: ...


class FRED(Client):
    """The Federal Reserve Economic Data API, blocking.

    Parameters
    ----------
    api_key
        A FRED key. `None` leaves only `graph` usable.

    Examples
    --------
    .. code-block:: python

        with FRED(api_key=key) as api:
            page = api.series.observations("GNPCA", limit=10)
    """

    HOST    = "https://api.stlouisfed.org/fred"
    ADAPTER = MsgspecAdapter
    CODECS  = {"text/xml": FREDCodec(), "application/xml": FREDCodec()}
    ERRORS  = {400: FREDError}

    def __init__(self, api_key: str | None = None, **settings: Any) -> None:
        auth = ApiKeyAuth(api_key, "api_key", "query") if api_key else None
        super().__init__(auth=auth, **settings)

    @namespace()
    def series(self) -> SeriesNamespace: ...

    @namespace()
    def graph(self) -> GraphNamespace: ...
