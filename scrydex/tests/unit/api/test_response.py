from __future__ import annotations
from datetime import UTC, datetime
import json

import pytest

from scrydex.api import ScrydexResponse
from scrydex.api import response as response_module


PAGE = {
    "page": 1,
    "page_size": 100,
    "count": 2,
    "total_count": 2,
    "data": [1, 2],
}


@pytest.fixture
def parses(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record each body passed to the JSON decoder in call order."""
    seen: list[str] = []
    loads = json.loads

    def counted(body, *args, **kwargs):
        """Record each decode and delegate to the original decoder."""
        seen.append(body)
        return loads(body, *args, **kwargs)

    monkeypatch.setattr(response_module.json, "loads", counted)
    return seen


def _response(payload: dict) -> ScrydexResponse:
    return ScrydexResponse(
        path       = "/pokemon/v1/cards",
        params     = "page=1",
        body       = json.dumps(payload),
        fetched_at = datetime.now(UTC),
    )


def test_a_body_is_parsed_once_however_often_it_is_read(parses) -> None:
    """Check that repeated reads reuse a single JSON parse."""
    response = _response(PAGE)
    assert len(parses) == 1

    # Match the order of the six reads in the page walk.
    for _ in range(3):
        assert response.total_count == 2
    assert response.data == [1, 2]
    assert response.total_count == 2
    assert response.data == [1, 2]

    assert len(parses) == 1


def test_the_decoded_envelope_stays_out_of_the_repr(parses) -> None:
    """Check that repr omits the parsed payload and equality holds."""
    response = _response(PAGE)
    assert "_envelope" not in repr(response)
    assert response == ScrydexResponse(
        path       = response.path,
        params     = response.params,
        body       = response.body,
        fetched_at = response.fetched_at,
    )


def test_a_record_body_still_raises_on_a_collection_read(parses) -> None:
    """Check that a single-record response has no collection total."""
    response = _response({"data": {"id": "base1-4"}})
    assert response.data == {"id": "base1-4"}
    with pytest.raises(KeyError):
        response.total_count
