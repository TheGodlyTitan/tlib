from __future__ import annotations
from datetime import UTC, datetime
import json

import pytest

from scrydex.api import ScrydexResponse
from scrydex.errors import APIError


NOW = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


def response(body: str) -> ScrydexResponse:
    """Return an answer to the first page of cards."""
    return ScrydexResponse("/pokemon/v1/cards", "page=1", body, NOW)


@pytest.mark.parametrize("spelling", ["total_count", "totalCount"])
def test_a_page_is_read_in_both_spellings(spelling: str):
    page = response(json.dumps({"data": [1, 2], spelling: 2}))
    assert page.data == [1, 2]
    assert page.total_count == 2
    assert "data" not in repr(page)


def test_one_record_has_no_total():
    assert response('{"data": {"id": "a"}}').total_count is None


def test_one_unreadable_name_does_not_lose_the_page():
    # A lone surrogate is legal JSON that a strict parser refuses.
    page = response('{"data": [{"id": "ok"}, {"id": "\\ud83d"}]}')
    assert page.data[0] == {"id": "ok"}


@pytest.mark.parametrize("body", ["", "[]", "{}", "[" * 100_000])
def test_a_body_that_is_not_an_answer_raises(body: str):
    with pytest.raises(APIError, match="not a Scrydex answer"):
        response(body)


def test_a_stored_answer_comes_back_as_it_was():
    page   = response('{"data": [], "total_count": 0}')
    stored = page.to_stored("v1")

    assert stored.request_key == "/pokemon/v1/cards?page=1"
    assert stored.api_version == "v1"
    assert ScrydexResponse.from_stored(stored) == page


def test_a_stamp_reaches_nested_records_and_leaves_the_original():
    record  = {"id": "a", "expansion": {"id": "b"}}
    stamped = response('{"data": 1}').stamp(record, "expansion")

    assert stamped["fetched_at"] == NOW.isoformat()
    assert stamped["expansion"] == {"id": "b", "fetched_at": NOW.isoformat()}
    assert record == {"id": "a", "expansion": {"id": "b"}}
    with pytest.raises(KeyError):
        response('{"data": 1}').stamp({"id": "a"}, "expansion")
