"""What a delivery body parses to, and in what order it is dispatched.

Every documented event name becomes its own class, the API's slug
becomes the SDK's `TCG`, and a name the SDK has never heard of is
delivered as the base event rather than dropped -- a new event type is
not a reason to stop telling the caller anything.

Nothing here reaches the API. Registration and filtering are in
test_dispatch.py; the socket and the signature in test_receiver.py.
"""
from __future__ import annotations
import json

import pytest

from scrydex.errors import WebhookError

from scrydex.events import (
    PopulationUpdate,
    PriceUpdate,
    UnknownEvent,
    parse_event,
)
from scrydex.lib import (
    PriceType,
    TCG,
)


def body(name: str, *expansion_ids: str, id: str = "evt_1") -> bytes:
    """A delivery body, as the API documents it."""
    return json.dumps(
        {
            "id": id,
            "name": name,
            "data": {"expansion_ids": list(expansion_ids)},
        },
    ).encode()


RAW_PRICES    = "pokemon.expansions.prices.raw_updated"
GRADED_PRICES = "pokemon.expansions.prices.graded_updated"
POP_REPORTS   = "pokemon.expansions.pop_reports.updated"


# Parsing


def test_each_documented_event_parses_to_its_own_class():
    """Preserve the game and distinguish price kinds from population data."""
    raw    = parse_event(body(RAW_PRICES, "base1"))
    graded = parse_event(body(GRADED_PRICES, "base1"))
    pop    = parse_event(body(POP_REPORTS, "base1"))

    assert isinstance(raw, PriceUpdate) and raw.type is PriceType.RAW
    assert isinstance(graded, PriceUpdate) and graded.type is PriceType.GRADED
    assert isinstance(pop, PopulationUpdate)
    assert raw.tcg is TCG.POKEMON


def test_the_api_slug_becomes_the_sdk_tcg():
    """
    `magicthegathering` on the wire is `TCG.MTG` here, so a handler
    compares against the same name the client namespace uses.
    """
    event = parse_event(body("magicthegathering.expansions.prices.raw_updated"))

    assert event.tcg is TCG.MTG
    assert event.tcg.package == "mtg"


def test_an_unknown_name_is_delivered_rather_than_dropped():
    """
    A name this SDK has not learned still reaches `on_event`, with its
    data intact -- the same tolerance an unrecognised enum member gets.
    """
    event = parse_event(body("pokemon.expansions.something.new", "base1"))

    assert isinstance(event, UnknownEvent)
    assert event.handlers() == ("on_event",)
    assert event.data["expansion_ids"] == ["base1"]


def test_a_body_that_is_not_an_event_raises():
    """Raise the same SDK error for invalid JSON and missing event fields."""
    with pytest.raises(WebhookError):
        parse_event(b"{}")

    with pytest.raises(WebhookError):
        parse_event(b"not json at all")


def test_dispatch_order_runs_specific_before_general():
    """
    The documented order, and the reason it is a tuple on the event: a
    raw price update is heard by the raw handler, then the one covering
    both kinds, then the catch-all.
    """
    event = parse_event(body(RAW_PRICES, "base1"))

    assert event.handlers() == (
        "on_raw_price_update",
        "on_price_update",
        "on_event",
    )
    assert parse_event(body(POP_REPORTS)).handlers() == (
        "on_pop_report_update",
        "on_event",
    )
