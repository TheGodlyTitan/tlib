"""What a delivery body becomes."""
from __future__ import annotations
import json

import pytest

from scrydex import WebhookError
from scrydex.events import (
    Event,
    PopulationUpdate,
    PriceUpdate,
    UnknownEvent,
    parse_event,
)
from scrydex.lib import TCG, PriceType

from support.deliveries import (
    GRADED_PRICES,
    POP_REPORTS,
    RAW_PRICES,
    delivery,
)


@pytest.mark.parametrize("name, event, handlers", [
    (RAW_PRICES, PriceUpdate, ("on_raw_price_update", "on_price_update")),
    (GRADED_PRICES, PriceUpdate, ("on_graded_price_update", "on_price_update")),
    (POP_REPORTS, PopulationUpdate, ("on_pop_report_update",)),
    ("pokemon.cards.created", UnknownEvent, ()),
])
def test_each_name_becomes_its_class(
    name: str, event: type[Event], handlers: tuple[str, ...],
):
    parsed = parse_event(delivery(name, "me1", "me2", id="evt_9"))
    assert type(parsed) is event
    assert (parsed.id, parsed.name, parsed.tcg) == ("evt_9", name, TCG.POKEMON)
    assert parsed.handlers() == (*handlers, "on_event")
    if event is not UnknownEvent:
        assert parsed.expansion_ids == ["me1", "me2"]


def test_a_price_update_says_which_prices():
    assert parse_event(delivery(RAW_PRICES)).type is PriceType.RAW
    assert parse_event(delivery(GRADED_PRICES)).type is PriceType.GRADED


@pytest.mark.parametrize("data", [
    '{"x": 1}', "{}", '{"expansion_ids": {"not": "a list"}}',
])
def test_an_unknown_event_keeps_its_data_as_it_came(data: str):
    # SDK-20: a missing list was added, and one of another shape refused.
    body   = f'{{"id": "1", "name": "chess.moved", "data": {data}}}'
    parsed = parse_event(body.encode())
    assert parsed.tcg is None
    assert parsed.data == json.loads(data)


def test_a_known_event_may_lack_its_expansions():
    parsed = parse_event(f'{{"id": "1", "name": "{RAW_PRICES}"}}'.encode())
    assert parsed.expansion_ids == []


@pytest.mark.parametrize("body", [
    b"", b"\xff", b"[]", b"{}", b'{"id": 1, "name": "x"}', b'{"id": "1"}',
    b'{"id": "1", "name": "x", "data": []}',
    delivery(RAW_PRICES, expansion_ids="me1"),
    delivery(RAW_PRICES, expansion_ids=[1]),
])
def test_anything_else_is_refused_without_repeating_it(body: bytes):
    with pytest.raises(WebhookError) as caught:
        parse_event(body)
    assert str(caught.value) == (
        "delivery body is not a valid Scrydex event payload"
    )
    assert caught.value.__suppress_context__


@pytest.mark.parametrize("name, warned", [
    ("digimon.expansions.prices.raw_updated", True), (RAW_PRICES, False),
])
def test_an_unknown_game_is_logged(
    caplog: pytest.LogCaptureFixture, name: str, warned: bool,
):
    parse_event(delivery(name))
    assert ("names no game" in caplog.text) is warned
