"""Covers the Open-Meteo example against captured bodies."""
from __future__ import annotations
from datetime import date, datetime

import pytest

from endpoint import RateLimitError
from endpoint.testing import MockTransport, Route
from captured import answer
from open_meteo import (
    InvalidForecastRequest,
    TemperatureUnit,
    WindSpeedUnit,
    DailySeries,
    OpenMeteo,
    Units,
)


FORECAST = answer("/v1/forecast", "open_meteo/forecast.json", "application/json")


def test_a_forecast_is_asked_for_and_read():
    transport = MockTransport([FORECAST])
    forecast  = OpenMeteo(transport=transport).forecast.retrieve(
        latitude  = 32.52,
        longitude = -93.75,
        hourly    = ["temperature_2m", "precipitation"],
        units     = Units(temperature_unit=TemperatureUnit.FAHRENHEIT),
    )
    assert transport.last.query == (
        ("latitude", "32.52"),
        ("longitude", "-93.75"),
        ("hourly", "temperature_2m,precipitation"),
        ("temperature_unit", "fahrenheit"),
    )
    assert forecast.hourly.time[0] == datetime(2026, 12, 21)
    assert forecast.hourly.values("temperature_2m") == [56.6, 54.9, 53.6]
    with pytest.raises(KeyError, match="'snow' is not in.*temperature_2m"):
        forecast.hourly.values("snow")


def test_a_daily_variable_may_be_a_time():
    series = DailySeries.model_validate({
        "time": ["2026-12-21"], "sunrise": ["2026-12-21T07:12"],
    })
    assert series.time == [date(2026, 12, 21)]
    assert series.values("sunrise") == ["2026-12-21T07:12"]


def test_units_spread_and_values_are_encoded():
    transport = MockTransport([FORECAST])
    units     = Units(
        temperature_unit = TemperatureUnit.FAHRENHEIT,
        wind_speed_unit  = WindSpeedUnit.MPH,
    )
    OpenMeteo(transport=transport).forecast.retrieve(
        latitude   = 0.00001,
        longitude  = -93.0,
        units      = units,
        start_date = date(2026, 1, 2),
        end_date   = date(2026, 1, 3),
    )
    assert dict(transport.last.query) == {
        "latitude":         "0.00001",
        "longitude":        "-93",
        "temperature_unit": "fahrenheit",
        "wind_speed_unit":  "mph",
        "start_date":       "2026-01-02",
        "end_date":         "2026-01-03",
    }


def test_the_archive_has_its_own_host():
    transport = MockTransport([
        answer("/v1/archive", "open_meteo/forecast.json", "application/json"),
    ])
    OpenMeteo(transport=transport).archive.retrieve(
        1, 2, date(2020, 1, 1), date(2020, 1, 2), hourly=["rain"],
    )
    assert transport.last.url.startswith("https://archive-api.open-meteo.com/")


def test_a_rejected_request_says_why():
    transport = MockTransport([
        answer("/v1/forecast", "open_meteo/error.json", "application/json", 400),
    ])
    with pytest.raises(InvalidForecastRequest, match="Invalid value"):
        OpenMeteo(transport=transport).forecast.retrieve(1, 2, hourly=["nope"])


def test_any_failure_says_why():
    said      = {"error": True, "reason": "Minutely API request limit exceeded."}
    transport = MockTransport([Route.json("GET", "/v1/forecast", said, 429)])
    with pytest.raises(RateLimitError, match="request limit exceeded"):
        OpenMeteo(transport=transport).forecast.retrieve(1, 2)
