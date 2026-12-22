"""Holds the NWS shapes, as `TypedDict` types.

A response stays a plain dictionary, which suits GeoJSON and JSON-LD:
both carry keys such as ``@id`` that are not Python names.
"""
from __future__ import annotations
from typing import Any, NotRequired, TypedDict


__all__ = (
    "ForecastProperties",
    "ForecastFeature",
    "PointProperties",
    "AlertCollection",
    "AlertProperties",
    "AlertFeature",
    "PointFeature",
    "Measurement",
    "LinkedPoint",
    "AlertEntry",
    "AlertFeed",
    "Period",
)


class PointProperties(TypedDict):
    """Which office and grid cell cover a point, and the links to both."""

    cwa:                 str
    gridId:              str
    gridX:               int
    gridY:               int
    forecast:            str
    forecastHourly:      str
    observationStations: str
    timeZone:            str


class PointFeature(TypedDict):
    """One point, as a GeoJSON feature."""

    id:         str
    type:       str
    geometry:   dict[str, Any] | None
    properties: PointProperties


LinkedPoint = TypedDict("LinkedPoint", {
    "@id":      str,
    "@type":    str,
    "geometry": str,
    "gridId":   str,
    "forecast": str,
})
"""One point as JSON-LD, its properties at the top level."""


class Measurement(TypedDict):
    """A value and its unit. The value is `None` where none was forecast."""

    unitCode: str
    value:    float | None


class Period(TypedDict):
    """One forecast period, about half a day."""

    number:           int
    name:             str
    startTime:        str
    endTime:          str
    isDaytime:        bool
    temperature:      int
    temperatureUnit:  str
    windSpeed:        str
    windDirection:    str
    shortForecast:    str
    detailedForecast: str
    icon:             str

    probabilityOfPrecipitation: Measurement


class ForecastProperties(TypedDict):
    """A forecast's periods and when they were generated."""

    updateTime: str
    periods:    list[Period]


class ForecastFeature(TypedDict):
    """One grid cell's forecast."""

    type:       str
    properties: ForecastProperties


class AlertProperties(TypedDict):
    """One alert."""

    id:       str
    event:    str
    severity: str
    areaDesc: str
    expires:  str
    headline: NotRequired[str | None]


class AlertFeature(TypedDict):
    """One alert, as a GeoJSON feature."""

    id:         str
    properties: AlertProperties


class AlertCollection(TypedDict):
    """Active alerts, as GeoJSON."""

    title:    str
    updated:  str
    features: list[AlertFeature]


class AlertEntry(TypedDict):
    """One alert, as an Atom entry with CAP elements."""

    id:       str
    title:    str
    event:    str
    severity: str
    areaDesc: str
    expires:  str


class AlertFeed(TypedDict):
    """Active alerts, as Atom. `entry` is absent when there are none."""

    title:   str
    updated: str
    entry:   NotRequired[list[AlertEntry]]
