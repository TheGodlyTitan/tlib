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
    XMLCodec,
    Client,
    Stream,
    Query,
)

from .errors import FREDError
from .models import FileType, Observations, SeriesList, Series
from .auth import MissingKey

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Unpack

    from endpoint import ClientOptions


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


def next_offset(
    page: Observations, sent: Mapping[str, Any],
) -> dict[str, object] | None:
    """Return the offset after this page, or `None` on the last."""
    following = page.offset + page.limit
    return {"offset": following} if following < page.count else None


class SeriesNamespace(Namespace[Series]):
    """Series, and the values in one."""

    PATH = "/series"

    @operation.get(
        "/",
        response = SeriesList,
        unwrap   = lambda found: found.series[0],
    )
    def retrieve(
        self,
        series_id: Annotated[str, Query()],
        file_type: Annotated[FileType, Query()] = FileType.JSON,
    ) -> Series:
        """Return one series. FRED answers an unknown ID with a 400."""
        ...

    @operation.get("/observations", next_page=next_offset)
    def observations(
        self,
        series_id: Annotated[str, Query()],
        start:     Annotated[date | None, Query("observation_start")] = None,
        end:       Annotated[date | None, Query("observation_end")]   = None,
        limit:     Annotated[int, Query()]                            = 100_000,
        offset:    Annotated[int, Query()]                            = 0,
        file_type: Annotated[FileType, Query()]                       = FileType.JSON,
    ) -> Observations: ...


class GraphNamespace(Namespace[list[dict[str, str]]]):
    """CSV downloads, served by the website and needing no key."""

    PATH = "/graph/fredgraph.csv"
    HOST = "https://fred.stlouisfed.org"
    AUTH = False

    @operation.get("/", media_type="application/csv")
    def rows(
        self,
        series_id: Annotated[str, Query("id")],
        start:     Annotated[date | None, Query("cosd")] = None,
        end:       Annotated[date | None, Query("coed")] = None,
    ) -> list[dict[str, str]]: ...

    @operation.get("/", media_type="application/csv")
    def download(
        self,
        series_id: Annotated[str, Query("id")],
        start:     Annotated[date | None, Query("cosd")] = None,
        end:       Annotated[date | None, Query("coed")] = None,
    ) -> Stream: ...


class FRED(Client):
    """The Federal Reserve Economic Data API, blocking.

    Parameters
    ----------
    api_key
        A FRED key. `None` leaves only `graph` usable, and any other call
        raises `ConfigurationError` before it is sent.

    Examples
    --------
    .. code-block:: python

        with FRED(api_key=key) as api:
            page = api.series.observations("GNPCA", limit=10)
    """

    HOST    = "https://api.stlouisfed.org/fred"
    ADAPTER = MsgspecAdapter
    CODECS  = {"text/xml": FREDCodec(), "application/xml": FREDCodec()}

    ERROR_BASE = FREDError

    def __init__(
        self, api_key: str | None = None, **options: Unpack[ClientOptions],
    ) -> None:
        auth = (
            ApiKeyAuth(api_key, "api_key", "query") if api_key
            else MissingKey()
        )
        super().__init__(auth=auth, **options)

    @staticmethod
    def error_message(body: Any) -> str | None:
        """Return FRED's message, which JSON and XML name differently."""
        message: str = body.get("error_message") or body["message"]
        return message

    @namespace()
    def series(self) -> SeriesNamespace: ...

    @namespace()
    def graph(self) -> GraphNamespace: ...
