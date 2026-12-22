"""Holds the Open-Meteo models: units to ask for, and series returned."""
from __future__ import annotations
from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


__all__ = (
    "PrecipitationUnit",
    "TemperatureUnit",
    "WindSpeedUnit",
    "DailySeries",
    "HourlySeries",
    "Forecast",
    "Series",
    "Units",
)


class TemperatureUnit(StrEnum):
    """How temperatures are returned."""

    CELSIUS    = "celsius"
    FAHRENHEIT = "fahrenheit"


class WindSpeedUnit(StrEnum):
    """How wind speeds are returned."""

    KMH   = "kmh"
    MS    = "ms"
    MPH   = "mph"
    KNOTS = "kn"


class PrecipitationUnit(StrEnum):
    """How precipitation is returned."""

    MILLIMETRE = "mm"
    INCH       = "inch"


class Units(BaseModel):
    """Units for one request. A field left `None` uses the API's own."""

    temperature_unit:   TemperatureUnit | None   = None
    wind_speed_unit:    WindSpeedUnit | None     = None
    precipitation_unit: PrecipitationUnit | None = None


class Series(BaseModel):
    """One list per variable asked for, read with `values`.

    The caller chooses the variables, so none is declared here.
    """

    model_config = ConfigDict(extra="allow")

    def values(self, variable: str) -> list[float | str | None]:
        """Return one variable's values, aligned with `time`.

        Most are numbers. A variable that is a moment, such as
        ``sunrise``, arrives as ISO 8601 text.

        Raises
        ------
        `KeyError`
            If the response does not hold `variable`.
        """
        held = self.model_extra or {}
        if variable not in held:
            known = ", ".join(held) or "no variables"
            raise KeyError(
                f"{variable!r} is not in this response, which holds: {known}",
            )
        found: list[float | str | None] = held[variable]
        return found


class HourlySeries(Series):
    """Hourly values. `time` is naive, in the response's own time zone."""

    time: list[datetime]


class DailySeries(Series):
    """Daily values."""

    time: list[date]


class Forecast(BaseModel):
    """One location's series. The location is the nearest grid cell."""

    latitude:           float
    longitude:          float
    elevation:          float
    timezone:           str
    utc_offset_seconds: int
    hourly_units:       dict[str, str]      = {}
    daily_units:        dict[str, str]      = {}
    hourly:             HourlySeries | None = None
    daily:              DailySeries | None  = None
