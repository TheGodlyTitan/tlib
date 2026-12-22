"""Covers the National Weather Service example against captured bodies."""
from __future__ import annotations

import pytest

from endpoint import ResponseDecodingError
from endpoint.testing import MockTransport, Route
from captured import answer
from nws import (
    InvalidParameter,
    ForecastFeature,
    WeatherNotFound,
    ATOM_FEED,
    LINKED,
    NWS,
)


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
    linked = api.points.retrieve.using(LINKED)(32.52, -93.75)
    assert transport.last.headers["Accept"] == "application/ld+json"
    assert linked["@id"] == point["id"]
    assert linked["gridId"] == point["properties"]["gridId"]


@pytest.mark.parametrize("given, sent", [
    (None, {"User-Agent": "mine/1"}),
    ({"user-agent": "other/2"}, {"user-agent": "other/2"}),
])
def test_a_caller_may_replace_the_user_agent(given, sent):
    transport = MockTransport([
        answer(POINT, "nws/point.json", "application/geo+json"),
    ])
    api = NWS("mine/1", transport=transport, headers=given)
    api.points.retrieve(32.52, -93.75)
    accept = {"Accept": "application/geo+json"}
    assert transport.last.headers == {**sent, **accept}


def test_a_link_leads_to_the_forecast():
    api, _ = nws(
        answer(POINT, "nws/point.json", "application/geo+json"),
        answer("/gridpoints/SHV/74,68/forecast", "nws/forecast.json",
               "application/geo+json"),
    )
    link     = api.points.retrieve(32.52, -93.75)["properties"]["forecast"]
    followed = api.follow(link, ForecastFeature)
    assert followed == api.gridpoints.forecast("SHV", 74, 68)
    period = followed["properties"]["periods"][0]
    assert period["temperature"] == 70
    assert period["windDirection"] == "S"
    assert period["probabilityOfPrecipitation"]["value"] == 2
    assert period["detailedForecast"].startswith("Partly sunny")


def test_alerts_agree_across_json_and_atom():
    api, transport = nws(
        answer(ACTIVE, "nws/alerts.json", "application/geo+json"),
    )
    [alert] = api.alerts.active(area=["TX", "LA"])["features"]
    assert transport.last.query == (("area", "TX,LA"),)
    transport.add(answer(ACTIVE, "nws/alerts.atom", "application/atom+xml"))
    [entry] = api.alerts.active.using(ATOM_FEED)(area=["TX", "LA"])["entry"]
    assert transport.last.query == (("area", "TX,LA"),)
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


def test_a_rejected_parameter_is_named_with_what_it_takes():
    api, _ = nws(
        answer(ACTIVE, "nws/rejected.json", "application/problem+json", 400),
    )
    with pytest.raises(InvalidParameter, match="enumeration") as caught:
        api.alerts.active(area=["ZZ"])
    assert caught.value.parameters == ("query.area[0]",)
    assert '"TX"' in str(caught.value)
