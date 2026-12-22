"""Checks the FRED client against the live, read-only API."""
from __future__ import annotations
from datetime import date

import pytest

from endpoint import BadRequestError, NotFoundError
from fred import (
    FileType,
    FRED,
)


SERIES = "GNPCA"
RANGE  = {"start": date(2000, 1, 1), "end": date(2004, 1, 1)}


@pytest.fixture(scope="module")
def api(fred_key):
    with FRED(fred_key) as client:
        yield client


@pytest.mark.parametrize("kind", FileType)
def test_a_series_is_retrieved(api, kind):
    series = api.series.retrieve(SERIES, kind)
    assert (series.id, series.frequency) == (SERIES, "Annual")
    assert series.observation_start == date(1929, 1, 1)


def test_both_formats_and_the_csv_agree_on_a_range(api):
    page = api.series.observations(SERIES, **RANGE)
    assert page == api.series.observations(
        SERIES, file_type=FileType.XML, **RANGE,
    )
    dates = [item.date for item in page.observations]
    assert (page.count, dates[0], dates[-1]) == (5, *RANGE.values())

    rows = api.graph.rows(SERIES, **RANGE)
    assert [float(row[SERIES]) for row in rows] == [
        item.number for item in page.observations
    ]
    with api.graph.download(SERIES, **RANGE) as stream:
        assert len(b"".join(stream).splitlines()) == len(rows) + 1


@pytest.mark.parametrize("kind", FileType)
def test_a_walk_reaches_the_end(api, kind):
    listing = api.series.observations
    asked   = {"limit": 3, "file_type": kind, **RANGE}
    assert [len(page.items) for page in listing.pages(SERIES, **asked)] == [3, 2]
    assert len(list(listing.items(SERIES, **asked))) == 5


@pytest.mark.parametrize("kind", FileType)
def test_an_unknown_series_is_explained(api, kind):
    with pytest.raises(BadRequestError, match="does not exist"):
        api.series.retrieve("NOSUCHSERIESXYZ", kind)


def test_an_unknown_path_and_a_bad_key_are_explained(api):
    with pytest.raises(NotFoundError, match="Not Found"):
        api.request("GET", "/nope", dict)
    with FRED("0" * 32) as refused:
        with pytest.raises(BadRequestError, match="not registered"):
            refused.series.retrieve(SERIES)
