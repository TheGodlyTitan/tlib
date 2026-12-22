"""Open-Meteo reference example."""
from .client import OpenMeteo
from .errors import InvalidForecastRequest
from .models import (
    PrecipitationUnit,
    TemperatureUnit,
    WindSpeedUnit,
    HourlySeries,
    DailySeries,
    Forecast,
    Units,
)

__all__ = (
    "InvalidForecastRequest",
    "PrecipitationUnit",
    "TemperatureUnit",
    "WindSpeedUnit",
    "HourlySeries",
    "DailySeries",
    "OpenMeteo",
    "Forecast",
    "Units",
)
