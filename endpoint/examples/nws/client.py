"""Holds the NWS client, one API answering in several formats."""
from __future__ import annotations
from collections.abc import Sequence
from typing import TYPE_CHECKING, Annotated, Any

from endpoint import (
    StdlibAdapter,
    QueryStyle,
    namespace,
    operation,
    Namespace,
    Response,
    Format,
    XMLCodec,
    Client,
    Header,
    Query,
    Path,
)

from .errors import InvalidParameter, WeatherNotFound
from .models import (
    AlertCollection,
    ForecastFeature,
    PointFeature,
    LinkedPoint,
    AlertFeed,
)

if TYPE_CHECKING:
    from typing import Unpack

    from endpoint import ClientOptions


__all__ = (
    "format_degrees",
    "Gridpoints",
    "ATOM_FEED",
    "GEO_JSON",
    "JSON_LD",
    "LINKED",
    "Alerts",
    "Areas",
    "Points",
    "ATOM",
    "NWS",
)


GEO_JSON = "application/geo+json"
JSON_LD  = "application/ld+json"
ATOM     = "application/atom+xml"

LINKED    = Format(JSON_LD, LinkedPoint)
ATOM_FEED = Format(ATOM, AlertFeed)

Areas = Annotated[Sequence[str] | None, Query(style=QueryStyle.COMMA)]
"""State or marine area codes. Repeating the parameter keeps only the last."""


def format_degrees(value: float) -> str:
    """Return a coordinate as the API spells it: four places, no zeros.

    Any other spelling is answered with a redirect to this one.
    """
    return f"{value:.4f}".rstrip("0").rstrip(".")


class Points(Namespace[PointFeature]):
    """What covers one latitude and longitude."""

    PATH = "/points"

    @operation.get(
        
        "/{latitude},{longitude}",
        media_type = GEO_JSON,
        formats    = (LINKED,),
    )
    def retrieve(
        self,
        latitude:  Annotated[float, Path(encoder=format_degrees)],
        longitude: Annotated[float, Path(encoder=format_degrees)],
    ) -> PointFeature: ...


class Gridpoints(Namespace[ForecastFeature]):
    """Forecasts, by issuing office and grid cell."""

    PATH = "/gridpoints/{office}/{x},{y}"

    @operation.get("/forecast", media_type=GEO_JSON)
    def forecast(self, office: str, x: int, y: int) -> ForecastFeature: ...


class Alerts(Namespace[AlertCollection]):
    """Active watches, warnings and advisories."""

    PATH = "/alerts/active"

    @operation.get("/", media_type=GEO_JSON, formats=(ATOM_FEED,))
    def active(self, area: Areas = None) -> AlertCollection: ...

    @operation.get("/")
    def export(
        self,
        accept: Annotated[str, Header()],
        area:   Areas = None,
    ) -> Response:
        """Return the alerts undecoded, in the format `accept` asks for.

        The service answers a format it does not serve with GeoJSON and
        no error, so check `Response.media_type` before parsing.
        """
        ...


class NWS(Client):
    """The National Weather Service API, blocking.

    Parameters
    ----------
    user_agent
        Names the calling application. The service refuses requests
        without one, and asks that it say how to reach the operator.

    Examples
    --------
    .. code-block:: python

        with NWS("my-weather-app/1.0") as api:
            point    = api.points.retrieve(32.52, -93.75)
            link     = point["properties"]["forecast"]
            forecast = api.follow(link, ForecastFeature)
    """

    HOST          = "https://api.weather.gov"
    ADAPTER       = StdlibAdapter
    CODECS        = {ATOM: XMLCodec(lists=("entry",))}
    ERRORS        = {400: InvalidParameter, 404: WeatherNotFound}
    MAX_REDIRECTS = 2

    def __init__(
        self, user_agent: str, **options: Unpack[ClientOptions],
    ) -> None:
        given = options.get("headers") or {}
        options["headers"] = {"User-Agent": user_agent, **given}
        super().__init__(**options)

    @staticmethod
    def error_message(body: Any) -> str | None:
        """Return the problem's detail, then each parameter at fault."""
        faults = [
            ": ".join((fault["parameter"], fault["message"]))
            for fault in body.get("parameterErrors", ())
        ]
        return "; ".join((body["detail"], *faults))

    @namespace()
    def points(self) -> Points: ...

    @namespace()
    def gridpoints(self) -> Gridpoints: ...

    @namespace()
    def alerts(self) -> Alerts: ...
