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


class HourlySeries(BaseModel):
    """Hourly values, one list per variable asked for.

    `time` is naive and in the response's own time zone. Variables are
    chosen by the caller, so they are read with `values` and not
    declared here.
    """

    model_config = ConfigDict(extra="allow")

    time: list[datetime]

    def values(self, variable: str) -> list[float | None]:
        """Return one variable's values, aligned with `time`."""
        found: list[float | None] = (self.model_extra or {})[variable]
        return found


class DailySeries(BaseModel):
    """Daily values, one list per variable asked for."""

    model_config = ConfigDict(extra="allow")

    time: list[date]

    def values(self, variable: str) -> list[float | None]:
        """Return one variable's values, aligned with `time`."""
        found: list[float | None] = (self.model_extra or {})[variable]
        return found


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
