"""Covers the FRED example against captured bodies."""
from __future__ import annotations
from datetime import date
import json

import pytest

from endpoint import (
    ResponseValidationError,
    ResponseDecodingError,
    InternalServerError,
    ConfigurationError,
    BadRequestError,
    HTTPStatusError,
    RateLimitError,
)
from endpoint.testing import MockTransport, Route
from captured import EXAMPLES, answer
from fred import FRED, FileType, FREDError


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
    assert (series.id, series.popularity) == ("GNPCA", 39)


def test_pages_advance_the_offset():
    transport = MockTransport()
    body = json.loads(
        (EXAMPLES / "fred/tests/fixtures/observations.json").read_text("utf-8"),
    )
    transport.script(*(
        Route.json("GET", VALUES, {**body, "count": 5, "offset": at})
        for at in (0, 2, 4)
    ))
    api   = FRED("k3y", transport=transport)
    pages = list(api.series.observations.pages("GNPCA", limit=2))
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
    assert caught.value.reason.startswith("Bad Request")
    assert isinstance(caught.value, BadRequestError)


@pytest.mark.parametrize("status, framework", [
    (423, HTTPStatusError), (429, RateLimitError), (500, InternalServerError),
])
def test_every_fred_failure_carries_its_reason(status, framework):
    said = {"error_code": status, "error_message": "Slow down."}
    api  = FRED("k3y", transport=MockTransport([
        Route.json("GET", "/fred/series", said, status),
    ]))
    with pytest.raises(FREDError, match="Slow down.") as caught:
        api.series.retrieve("GNPCA")
    assert isinstance(caught.value, framework)
    assert caught.value.reason == "Slow down."


def test_without_a_key_only_the_graph_is_reached():
    transport = MockTransport([
        answer("/graph/fredgraph.csv", "fred/graph.csv", "application/csv"),
    ])
    api = FRED(transport=transport)
    with pytest.raises(ConfigurationError, match="needs a FRED key"):
        api.series.retrieve("GNPCA")
    assert transport.calls == []
    assert api.graph.rows("GNPCA")


def test_a_walk_keeps_its_date_range_and_format():
    transport = MockTransport([
        answer(VALUES, "fred/observations.xml", "text/xml"),
    ])
    pages = FRED("k3y", transport=transport).series.observations.pages(
        "GNPCA", start=date(2020, 1, 1), end=date(2021, 1, 1),
        file_type=FileType.XML,
    )
    next(pages)
    sent = dict(transport.last.query)
    assert sent["observation_start"] == "2020-01-01"
    assert sent["observation_end"]   == "2021-01-01"
    assert sent["file_type"]         == "xml"


def test_csv_rows_and_the_same_file_streamed():
    transport = MockTransport([
        answer("/graph/fredgraph.csv", "fred/graph.csv", "application/csv"),
    ])
    api  = FRED("k3y", transport=transport)
    rows = api.graph.rows("GNPCA", start=date(2020, 1, 1))
    assert rows[0] == {"observation_date": "2020-01-01", "GNPCA": "20499.218"}
    assert transport.last.url.startswith("https://fred.stlouisfed.org/graph/")
    assert "k3y" not in str(transport.last.query)
    with api.graph.download("GNPCA", end=date(2021, 1, 1)) as stream:
        assert b"".join(stream).startswith(b"observation_date,GNPCA")
    assert transport.last.query == (("id", "GNPCA"), ("coed", "2021-01-01"))


def test_a_page_is_not_taken_for_the_csv_file():
    transport = MockTransport([
        Route("GET", "/graph/fredgraph.csv", 200, b"<html>",
              {"content-type": "text/html"}),
    ])
    with pytest.raises(ResponseDecodingError, match="text/html"):
        FRED("k3y", transport=transport).graph.download("GNPCA")
    assert transport.streams[0].closed


def test_xml_with_the_wrong_shape_is_a_validation_error():
    api = FRED("k3y", transport=MockTransport([
        Route("GET", VALUES, 200, b"<observations/>",
              {"content-type": "text/xml"}),
    ]))
    with pytest.raises(ResponseValidationError):
        api.series.observations("GNPCA")
