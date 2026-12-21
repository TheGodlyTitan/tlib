"""Who gets told, and what an event costs.

Registration is refused loudly -- a misspelled handler name comes back
with a suggestion rather than silently never firing -- and a filter
narrows what a handler sees without narrowing what the next one gets.
What an event costs is the other half: it clears exactly the one
``includes`` bit it invalidated, and asks nothing of an expansion it
never named, which is the whole of what an event is allowed to do for
free.

Nothing here reaches the API. Parsing is in test_models.py; the socket
and the signature in test_receiver.py.
"""
from __future__ import annotations
import json

import pytest

from scrydex.events import (
    EventDispatcher,
    parse_event,
    ReadyEvent,
)
from scrydex.lib import TCG
from scrydex.pokemon import PokemonCard
from scrydex.storage import (
    CardRepository,
    ScrydexStorage,
)

from support.payloads import (
    payload,
    stamped,
)
from support.prices import EVENT_PRICE as _price


CARD         = payload("card")
EXPANSION_ID = CARD["expansion"]["id"]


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


def priced(record: dict) -> dict:
    """
    The recorded card, plus the three includes the API serves.

    The fixture card carries no prices and no reports, and all three
    bits have to be set for a test to show that exactly one of them is
    cleared.
    """
    record = stamped(record)
    variant = {
        **record["variants"][0],
        "prices": [_price("raw"), _price("graded")],
        "pop_reports": [
            {
                "company":               "PSA",
                "total":                 10,
                "grade_total":           10,
                "qualified_grade_total": 0,
                "half_grade_total":      0,
                "grades":                [{"grade": "10", "count": 10}],
                "external_id":           "psa-1",
            },
        ],
    }
    return {**record, "variants": [variant]}


# Registration


def test_a_misspelled_handler_name_is_refused_with_a_suggestion():
    """Check that a typo suggests the registered raw-price handler name."""
    dispatcher = EventDispatcher()

    async def on_raw_prices_update(event):
        pass

    with pytest.raises(ValueError, match="on_raw_price_update"):
        dispatcher.event(on_raw_prices_update)


def test_a_plain_function_is_refused():
    """
    A `def` would be called and never awaited, so its body would not run
    and nothing would say why.
    """
    dispatcher = EventDispatcher()

    def on_event(event):
        pass

    with pytest.raises(TypeError, match="async def"):
        dispatcher.event(on_event)


def test_a_tcg_filter_is_refused_on_a_game_scoped_client():
    """Reject a conflicting game filter on a Pok?mon-scoped dispatcher."""
    dispatcher = EventDispatcher(TCG.POKEMON)

    async def handler(event):
        pass

    with pytest.raises(ValueError, match="already scoped to pokemon"):
        dispatcher.add("on_event", handler, tcg=TCG.GUNDAM)


async def test_several_handlers_can_share_one_event():
    """Call callbacks for a shared event name in registration order."""
    dispatcher = EventDispatcher()
    seen       = []

    @dispatcher.event("on_raw_price_update")
    async def first(event):
        seen.append("first")

    @dispatcher.event("on_raw_price_update")
    async def second(event):
        seen.append("second")

    await dispatcher.dispatch(parse_event(body(RAW_PRICES, "base1")))

    assert seen == ["first", "second"]


async def test_subclass_methods_are_collected_by_name():
    """What makes `MyClient().run()` need no registration step."""

    class Owner:
        def __init__(self):
            self.seen = []

        async def on_raw_price_update(self, event):
            self.seen.append(event.id)

    owner      = Owner()
    dispatcher = EventDispatcher()
    dispatcher.collect(owner)

    await dispatcher.dispatch(parse_event(body(RAW_PRICES, "base1")))

    assert owner.seen == ["evt_1"]


def test_a_misspelled_subclass_method_is_refused():
    """Reject an unknown `on_*` method when collecting subclass handlers."""
    class Owner:
        async def on_pop_reports_update(self, event):
            pass

    with pytest.raises(ValueError, match="on_pop_report_update"):
        EventDispatcher().collect(Owner())


# Filters


async def test_a_tcg_filter_skips_another_game():
    """Skip a Magic delivery for a handler filtered to Pok?mon."""
    dispatcher = EventDispatcher()
    seen       = []

    @dispatcher.event("on_event", tcg=TCG.POKEMON)
    async def pokemon_only(event):
        seen.append(event.tcg)

    await dispatcher.dispatch(parse_event(body(RAW_PRICES)))
    await dispatcher.dispatch(
        parse_event(body("magicthegathering.expansions.prices.raw_updated")),
    )

    assert seen == [TCG.POKEMON]


async def test_a_tcg_filter_never_matches_an_event_without_a_game():
    """
    `on_ready` belongs to no game, so "every Pokemon event" cannot
    sensibly include it.
    """
    dispatcher = EventDispatcher()
    seen       = []

    @dispatcher.event("on_event", tcg=TCG.POKEMON)
    async def pokemon_only(event):
        seen.append(event.name)

    await dispatcher.dispatch(ReadyEvent(id="ready", name="ready"))

    assert seen == []


async def test_an_expansion_filter_narrows_what_the_handler_sees():
    """
    The handler asked about one expansion, so it is handed one -- not a
    list of four it would have to filter again.
    """
    dispatcher = EventDispatcher()
    seen       = []

    @dispatcher.event("on_pop_report_update", expansion_ids=["base1"])
    async def watched(event):
        seen.append(event.expansion_ids)

    await dispatcher.dispatch(
        parse_event(body(POP_REPORTS, "base2", "base1", "base3")),
    )

    assert seen == [["base1"]]


async def test_an_expansion_filter_skips_an_event_it_does_not_name():
    """Accept a single expansion ID as the filter and skip other IDs."""
    dispatcher = EventDispatcher()
    seen       = []

    @dispatcher.event("on_pop_report_update", expansion_ids="base1")
    async def watched(event):
        seen.append(event.expansion_ids)

    await dispatcher.dispatch(parse_event(body(POP_REPORTS, "base2")))

    assert seen == []


async def test_the_original_event_reaches_later_handlers_whole():
    """Narrowing returns a copy; the event itself is frozen."""
    dispatcher = EventDispatcher()
    seen       = []

    @dispatcher.event("on_pop_report_update", expansion_ids=["base1"])
    async def narrowed(event):
        seen.append(("narrowed", event.expansion_ids))

    @dispatcher.event("on_pop_report_update")
    async def everything(event):
        seen.append(("everything", event.expansion_ids))

    await dispatcher.dispatch(parse_event(body(POP_REPORTS, "base1", "base2")))

    assert seen == [
        ("narrowed", ["base1"]),
        ("everything", ["base1", "base2"]),
    ]


async def test_a_handler_that_raises_does_not_stop_the_others():
    """Continue dispatch after a registered callback raises."""
    dispatcher = EventDispatcher()
    seen       = []

    @dispatcher.event("on_raw_price_update")
    async def explodes(event):
        raise RuntimeError("deliberate")

    @dispatcher.event("on_event")
    async def still_runs(event):
        seen.append(event.id)

    await dispatcher.dispatch(parse_event(body(RAW_PRICES, "base1")))

    assert seen == ["evt_1"]


# What an event costs


async def test_an_event_clears_only_what_it_invalidated(db_path):
    """
    The whole free half of webhook support: a raw price update makes the
    stored raw prices unreadable and leaves the rest of the card bought.
    """
    storage = ScrydexStorage(db_path)
    repo    = CardRepository(storage.connection, "scrydex_pokemon", PokemonCard)
    record  = priced(CARD)

    try:
        async with storage.transaction():
            await repo.upsert_card(record)

        # Seeded with all three includes, which is what the API serves.
        assert await repo.get_card(record["id"], raw_prices=True) is not None
        assert await repo.get_card(record["id"], graded_prices=True) is not None
        assert await repo.get_card(record["id"], pop_reports=True) is not None

        async with storage.transaction():
            cleared = await repo.mark_stale([EXPANSION_ID], raw_prices=True)

        assert cleared == 1
        # Raw prices now read as absent, so the next `get_card` asking
        # for them pays once -- and nothing else was touched.
        assert await repo.get_card(record["id"], raw_prices=True) is None
        assert await repo.get_card(record["id"], graded_prices=True) is not None
        assert await repo.get_card(record["id"], pop_reports=True) is not None
        assert await repo.get_card(record["id"]) == (
            PokemonCard.model_validate(record)
        )
    finally:
        await storage.close()


async def test_marking_stale_asks_nothing_of_an_unnamed_expansion(db_path):
    """Leave cached prices readable when no applicable include is stale."""
    storage = ScrydexStorage(db_path)
    repo    = CardRepository(storage.connection, "scrydex_pokemon", PokemonCard)
    record  = priced(CARD)

    try:
        async with storage.transaction():
            await repo.upsert_card(record)

        async with storage.transaction():
            # Another expansion, no includes asked for, and nothing at all.
            assert (
                await repo.mark_stale(["not-an-expansion"], raw_prices=True)
                == 0
            )
            assert await repo.mark_stale([EXPANSION_ID]) == 0
            assert await repo.mark_stale([], raw_prices=True) == 0

        assert await repo.get_card(record["id"], raw_prices=True) is not None
    finally:
        await storage.close()


# on_ready


async def test_on_ready_is_called_with_no_argument():
    """
    A start-up is a moment, not a payload, so the handler takes nothing
    -- the way every library with a `run()` spells it.
    """
    dispatcher = EventDispatcher()
    seen       = []

    @dispatcher.event
    async def on_ready():
        seen.append("ready")

    await dispatcher.dispatch(ReadyEvent(id="ready", name="ready"))

    assert seen == ["ready"]


async def test_on_ready_as_a_subclass_method_takes_only_self():
    """Invoke a bound readiness handler without a payload argument."""
    class Owner:
        def __init__(self):
            self.seen = []

        async def on_ready(self):
            self.seen.append("ready")

    owner      = Owner()
    dispatcher = EventDispatcher()
    dispatcher.collect(owner)

    await dispatcher.dispatch(ReadyEvent(id="ready", name="ready"))

    assert owner.seen == ["ready"]


async def test_the_catch_all_still_receives_the_ready_event():
    """
    `on_event` is typed against `Event` and must be told which one, even
    when the one that reached it is the argument-free event.
    """
    dispatcher = EventDispatcher()
    seen       = []

    @dispatcher.event
    async def on_event(event):
        seen.append(event.name)

    await dispatcher.dispatch(ReadyEvent(id="ready", name="ready"))

    assert seen == ["ready"]


def test_an_on_ready_that_wants_the_event_is_refused_at_registration():
    """
    Refused where it was written, rather than as a logged `TypeError`
    from inside the first dispatch.
    """
    dispatcher = EventDispatcher()

    async def on_ready(event):
        pass

    with pytest.raises(ValueError, match="takes no argument"):
        dispatcher.event(on_ready)


def test_a_handler_that_wants_no_event_is_refused_at_registration():
    """Reject a price callback that cannot accept the event argument."""
    dispatcher = EventDispatcher()

    async def on_raw_price_update():
        pass

    with pytest.raises(ValueError, match="one argument"):
        dispatcher.event(on_raw_price_update)


async def test_a_handler_taking_star_args_is_accepted():
    """Judged by whether the call would work, not by counting parameters."""
    dispatcher = EventDispatcher()
    seen       = []

    @dispatcher.event("on_ready")
    async def ready(*args):
        seen.append(args)

    @dispatcher.event("on_raw_price_update")
    async def priced(*args):
        seen.append(len(args))

    await dispatcher.dispatch(ReadyEvent(id="ready", name="ready"))
    await dispatcher.dispatch(parse_event(body(RAW_PRICES, "base1")))

    assert seen == [(), 1]
