"""Holds the NWS client, one API answering in several formats."""
from __future__ import annotations
from typing import Annotated, Any

from endpoint import (
    StdlibAdapter,
    namespace,
    operation,
    Namespace,
    OpMethod,
    Response,
    XMLCodec,
    Client,
    Header,
    Query,
    Path,
)

from .errors import WeatherNotFound
from .models import (
    AlertCollection,
    ForecastFeature,
    PointFeature,
    LinkedPoint,
    AlertFeed,
)


__all__ = (
    "format_degrees",
    "Gridpoints",
    "GEO_JSON",
    "JSON_LD",
    "Alerts",
    "Points",
    "ATOM",
    "NWS",
)


GEO_JSON = "application/geo+json"
JSON_LD  = "application/ld+json"
ATOM     = "application/atom+xml"


def format_degrees(value: float) -> str:
    """Return a coordinate as the API spells it: four places, no zeros.

    Any other spelling is answered with a redirect to this one.
    """
    return f"{value:.4f}".rstrip("0").rstrip(".")


class Points(Namespace[PointFeature]):
    """What covers one latitude and longitude."""

    PATH = "/points"

    @operation(
        OpMethod.GET,
        "/{latitude},{longitude}",
        media_type = GEO_JSON,
    )
    def retrieve(
        self,
        latitude:  Annotated[float, Path(encoder=format_degrees)],
        longitude: Annotated[float, Path(encoder=format_degrees)],
    ) -> PointFeature: ...

    @operation(
        OpMethod.GET,
        "/{latitude},{longitude}",
        media_type = JSON_LD,
    )
    def linked(
        self,
        latitude:  Annotated[float, Path(encoder=format_degrees)],
        longitude: Annotated[float, Path(encoder=format_degrees)],
    ) -> LinkedPoint: ...


class Gridpoints(Namespace[ForecastFeature]):
    """Forecasts, by issuing office and grid cell."""

    PATH = "/gridpoints/{office}/{x},{y}"

    @operation(OpMethod.GET, "/forecast", media_type=GEO_JSON)
    def forecast(self, office: str, x: int, y: int) -> ForecastFeature: ...


class Alerts(Namespace[AlertCollection]):
    """Active watches, warnings and advisories."""

    PATH = "/alerts/active"

    @operation(OpMethod.GET, "/", media_type=GEO_JSON)
    def active(
        self, area: Annotated[str | None, Query()] = None,
    ) -> AlertCollection: ...

    @operation(OpMethod.GET, "/", media_type=ATOM)
    def feed(
        self, area: Annotated[str | None, Query()] = None,
    ) -> AlertFeed: ...

    @operation(OpMethod.GET, "/")
    def export(
        self,
        accept: Annotated[str, Header()],
        area:   Annotated[str | None, Query()] = None,
    ) -> Response:
        """Return the alerts undecoded, in the format `accept` names."""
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
    ERRORS        = {404: WeatherNotFound}
    MAX_REDIRECTS = 2

    def __init__(self, user_agent: str, **settings: Any) -> None:
        headers = {"User-Agent": user_agent, **settings.pop("headers", {})}
        super().__init__(headers=headers, **settings)

    @namespace()
    def points(self) -> Points: ...

    @namespace()
    def gridpoints(self) -> Gridpoints: ...

    @namespace()
    def alerts(self) -> Alerts: ...
