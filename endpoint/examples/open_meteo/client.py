"""Holds the Open-Meteo client, whose requests are all query string."""
from __future__ import annotations
from typing import Annotated, Any
from collections.abc import Sequence
from datetime import date

from endpoint import (
    PydanticAdapter,
    QueryStyle,
    namespace,
    operation,
    Namespace,
    Client,
    Query,
)

from .errors import InvalidForecastRequest
from .models import Forecast, Units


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

    @operation.get("/")
    def retrieve(
        self,
        latitude:   Annotated[float, Query(encoder=format_degrees)],
        longitude:  Annotated[float, Query(encoder=format_degrees)],
        hourly:     Variables                                     = None,
        daily:      Variables                                     = None,
        units:      Annotated[Units | None, Query(spread=True)]   = None,
        timezone:   Annotated[str | None, Query()]                = None,
        days:       Annotated[int | None, Query("forecast_days")] = None,
        start_date: Annotated[date | None, Query()]               = None,
        end_date:   Annotated[date | None, Query()]               = None,
    ) -> Forecast:
        """Return the forecast for the nearest grid cell.

        Parameters
        ----------
        days
            How many days to forecast. The API rejects it together with
            dates.
        start_date, end_date
            The range to cover. The API rejects one without the other.
        """
        ...


class ArchiveNamespace(Namespace[Forecast]):
    """Past weather, which Open-Meteo serves from a host of its own."""

    PATH = "/v1/archive"
    HOST = "https://archive-api.open-meteo.com"

    @operation.get("/")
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
                latitude  = 32.52,
                longitude = -93.75,
                hourly    = ["temperature_2m", "precipitation"],
                units     = Units(temperature_unit=TemperatureUnit.FAHRENHEIT),
            )
    """

    HOST    = "https://api.open-meteo.com"
    ADAPTER = PydanticAdapter
    ERRORS  = {400: InvalidForecastRequest}

    @staticmethod
    def error_message(body: Any) -> str | None:
        """Return the message the API puts on an error body."""
        message: str = body["reason"]
        return message

    @namespace()
    def forecast(self) -> ForecastNamespace: ...

    @namespace()
    def archive(self) -> ArchiveNamespace: ...
