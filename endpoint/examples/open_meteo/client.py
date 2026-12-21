"""Holds the Open-Meteo client, whose requests are all query string."""
from __future__ import annotations
from typing import Annotated
from collections.abc import Sequence
from datetime import date

from endpoint import (
    PydanticAdapter,
    QueryStyle,
    namespace,
    operation,
    Namespace,
    OpMethod,
    Client,
    Query,
)

from .errors import InvalidForecastRequest
from .models import Forecast, TemperatureUnit, Units


__all__ = (
    "ForecastNamespace",
    "ArchiveNamespace",
    "format_degrees",
    "OpenMeteo",
    "Variables",
)


def format_degrees(value: float) -> str:
    """Return a coordinate in plain decimal, never as an exponent."""
    return f"{value:.6f}".rstrip("0").rstrip(".")


Variables = Annotated[Sequence[str] | None, Query(style=QueryStyle.COMMA)]
"""Variable names, sent as one comma-separated value."""


class ForecastNamespace(Namespace[Forecast]):
    """The forecast for one location."""

    PATH = "/v1/forecast"

    @operation(OpMethod.GET, "/")
    def retrieve(
        self,
        latitude:         Annotated[float, Query(encoder=format_degrees)],
        longitude:        Annotated[float, Query(encoder=format_degrees)],
        hourly:           Variables                                       = None,
        daily:            Variables                                       = None,
        temperature_unit: Annotated[TemperatureUnit | str | None, Query()] = None,
        units:            Annotated[Units | None, Query(spread=True)]     = None,
        timezone:         Annotated[str | None, Query()]                  = None,
        days:             Annotated[int | None, Query("forecast_days")]   = None,
        start_date:       Annotated[date | None, Query()]                 = None,
        end_date:         Annotated[date | None, Query()]                 = None,
    ) -> Forecast: ...


class ArchiveNamespace(Namespace[Forecast]):
    """Past weather, which Open-Meteo serves from a host of its own."""

    PATH = "/v1/archive"
    HOST = "https://archive-api.open-meteo.com"

    @operation(OpMethod.GET, "/")
    def retrieve(
        self,
        latitude:   Annotated[float, Query(encoder=format_degrees)],
        longitude:  Annotated[float, Query(encoder=format_degrees)],
        start_date: Annotated[date, Query()],
        end_date:   Annotated[date, Query()],
        hourly:     Variables                                   = None,
        daily:      Variables                                   = None,
        units:      Annotated[Units | None, Query(spread=True)] = None,
        timezone:   Annotated[str | None, Query()]              = None,
    ) -> Forecast: ...


class OpenMeteo(Client):
    """The Open-Meteo API, blocking and needing no credentials.

    Examples
    --------
    .. code-block:: python

        with OpenMeteo() as api:
            forecast = api.forecast.retrieve(
                latitude         = 32.52,
                longitude        = -93.75,
                hourly           = ["temperature_2m", "precipitation"],
                temperature_unit = "fahrenheit",
            )
    """

    HOST    = "https://api.open-meteo.com"
    ADAPTER = PydanticAdapter
    ERRORS  = {400: InvalidForecastRequest}

    @namespace()
    def forecast(self) -> ForecastNamespace: ...

    @namespace()
    def archive(self) -> ArchiveNamespace: ...
