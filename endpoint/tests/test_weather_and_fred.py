"""Covers the Open-Meteo, NWS and FRED examples against captured bodies."""
from __future__ import annotations
from datetime import date, datetime
from pathlib import Path
import json

import pytest

from endpoint import ResponseDecodingError, ResponseValidationError
from endpoint.testing import MockTransport, Route
from fred import FRED, FileType, FREDError
from nws import NWS, ForecastFeature, WeatherNotFound
from open_meteo import (
    InvalidForecastRequest,
    TemperatureUnit,
    WindSpeedUnit,
    OpenMeteo,
    Units,
)


EXAMPLES = Path(__file__).parents[1] / "examples"


def answer(
    path: str, fixture: str, media: str, status: int = 200,
) -> Route:
    """Return a route serving one captured fixture under its media type."""
    api, name = fixture.split("/")
    content   = (EXAMPLES / api / "fixtures" / name).read_bytes()
    return Route("GET", path, status, content, {"content-type": media})


# ── Open-Meteo ───────────────────────────────────────────────────────────────

FORECAST = answer("/v1/forecast", "open_meteo/forecast.json", "application/json")


def test_a_forecast_is_asked_for_and_read():
    transport = MockTransport([FORECAST])
    forecast  = OpenMeteo(transport=transport).forecast.retrieve(
        latitude         = 32.52,
        longitude        = -93.75,
        hourly           = ["temperature_2m", "precipitation"],
        temperature_unit = "fahrenheit",
    )
    assert transport.last.query == (
        ("latitude", "32.52"),
        ("longitude", "-93.75"),
        ("hourly", "temperature_2m,precipitation"),
        ("temperature_unit", "fahrenheit"),
    )
    assert forecast.hourly.time[0] == datetime(2026, 12, 21)
    assert forecast.hourly.values("temperature_2m") == [56.6, 54.9, 53.6]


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
    )
    assert dict(transport.last.query) == {
        "latitude":         "0.00001",
        "longitude":        "-93",
        "temperature_unit": "fahrenheit",
        "wind_speed_unit":  "mph",
        "start_date":       "2026-01-02",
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


# ── National Weather Service ─────────────────────────────────────────────────

POINT  = "/points/32.52,-93.75"
ACTIVE = "/alerts/active"


def nws(*routes: Route) -> tuple[NWS, MockTransport]:
    """Return a client over canned answers, and its transport."""
    transport = MockTransport(routes)
    return NWS("endpoint-tests/0.1", transport=transport), transport


def test_one_point_in_two_representations():
    api, transport = nws(answer(POINT, "nws/point.json", "application/geo+json"))
    point = api.points.retrieve(32.52, -93.75)
    assert transport.last.headers["Accept"] == "application/geo+json"
    assert transport.last.headers["User-Agent"] == "endpoint-tests/0.1"

    transport.add(answer(POINT, "nws/point_ld.json", "application/ld+json"))
    linked = api.points.linked(32.52, -93.75)
    assert transport.last.headers["Accept"] == "application/ld+json"
    assert linked["@id"] == point["id"]
    assert linked["gridId"] == point["properties"]["gridId"]


def test_a_link_leads_to_the_forecast():
    api, _ = nws(
        answer(POINT, "nws/point.json", "application/geo+json"),
        answer("/gridpoints/SHV/74,68/forecast", "nws/forecast.json",
               "application/geo+json"),
    )
    link     = api.points.retrieve(32.52, -93.75)["properties"]["forecast"]
    followed = api.follow(link, ForecastFeature)
    assert followed == api.gridpoints.forecast("SHV", 74, 68)
    assert followed["properties"]["periods"][0]["temperature"] == 70


def test_alerts_agree_across_json_and_atom():
    api, transport = nws(
        answer(ACTIVE, "nws/alerts.json", "application/geo+json"),
    )
    [alert] = api.alerts.active(area="TX")["features"]
    transport.add(answer(ACTIVE, "nws/alerts.atom", "application/atom+xml"))
    [entry] = api.alerts.feed(area="TX")["entry"]
    for key in ("event", "severity", "areaDesc", "expires"):
        assert entry[key] == alert["properties"][key]


def test_the_format_may_be_chosen_per_call():
    api, transport = nws(answer(ACTIVE, "nws/alerts.atom", "application/atom+xml"))
    reply = api.alerts.export("application/atom+xml")
    assert transport.last.headers["accept"] == "application/atom+xml"
    assert reply.media_type == "application/atom+xml"
    assert reply.text().startswith("<?xml")


def test_an_answer_in_the_wrong_format_is_refused():
    api, _ = nws(answer(ACTIVE, "nws/alerts.atom", "application/atom+xml"))
    with pytest.raises(ResponseDecodingError):
        api.alerts.active()


def test_a_problem_document_explains_the_failure():
    api, _ = nws(
        answer("/points/0,0", "nws/problem.json", "application/problem+json", 404),
    )
    with pytest.raises(WeatherNotFound, match="requested point 0,0"):
        api.points.retrieve(0, 0)


# ── FRED ─────────────────────────────────────────────────────────────────────

VALUES = "/fred/series/observations"


def test_json_and_xml_build_the_same_models():
    transport = MockTransport()
    api       = FRED("k3y", transport=transport)
    transport.script(
        answer(VALUES, "fred/observations.json", "application/json"),
        answer(VALUES, "fred/observations.xml", "text/xml"),
        answer("/fred/series", "fred/series.json", "application/json"),
        answer("/fred/series", "fred/series.xml", "text/xml"),
    )
    page = api.series.observations("GNPCA")
    assert page == api.series.observations("GNPCA", file_type=FileType.XML)
    assert ("file_type", "xml") in transport.last.query
    assert [o.number for o in page.observations] == [1065.9, None]
    assert page.observations[0].date == date(1929, 1, 1)

    series = api.series.retrieve("GNPCA")
    assert series == api.series.retrieve("GNPCA", file_type=FileType.XML)
    assert series.series[0].popularity == 39


def test_pages_advance_the_offset():
    transport = MockTransport()
    body = json.loads(
        (EXAMPLES / "fred/fixtures/observations.json").read_text("utf-8"),
    )
    transport.script(*(
        Route.json("GET", VALUES, {**body, "count": 5, "offset": at})
        for at in (0, 2, 4)
    ))
    api   = FRED("k3y", transport=transport)
    pages = list(api.series.pages("GNPCA", limit=2))
    assert [page.offset for page in pages] == [0, 2, 4]
    assert ("offset", "4") in transport.last.query


@pytest.mark.parametrize("name, media", [
    ("error.json", "application/json"), ("error.xml", "text/xml"),
])
def test_an_error_is_read_from_either_format(name, media):
    api = FRED("k3y", transport=MockTransport([
        answer("/fred/series", f"fred/{name}", media, 400),
    ]))
    with pytest.raises(FREDError, match="api_key is not registered") as caught:
        api.series.retrieve("GNPCA")
    assert "k3y" not in str(caught.value)


def test_csv_rows_and_the_same_file_streamed():
    transport = MockTransport([
        answer("/graph/fredgraph.csv", "fred/graph.csv", "application/csv"),
    ])
    api  = FRED("k3y", transport=transport)
    rows = api.graph.rows("GNPCA", start=date(2020, 1, 1))
    assert rows[0] == {"observation_date": "2020-01-01", "GNPCA": "20499.218"}
    assert transport.last.url.startswith("https://fred.stlouisfed.org/graph/")
    assert "k3y" not in str(transport.last.query)
    with api.graph.download("GNPCA") as stream:
        assert b"".join(stream).startswith(b"observation_date,GNPCA")


def test_xml_with_the_wrong_shape_is_a_validation_error():
    api = FRED("k3y", transport=MockTransport([
        Route("GET", VALUES, 200, b"<observations/>",
              {"content-type": "text/xml"}),
    ]))
    with pytest.raises(ResponseValidationError):
        api.series.observations("GNPCA")
