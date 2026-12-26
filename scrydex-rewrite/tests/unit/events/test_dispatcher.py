"""Who may handle an event, and who is called with what."""
from __future__ import annotations
import asyncio

import pytest

from scrydex.events import EventDispatcher, ReadyEvent, parse_event
from scrydex.lib import TCG

from support.deliveries import POP_REPORTS, RAW_PRICES, delivery


READY = ReadyEvent(id="ready", name="ready")


# ── Registration ─────────────────────────────────────────────────────────────

def test_a_misspelled_name_is_refused_with_a_suggestion():
    async def on_raw_prices_update(event): ...

    with pytest.raises(ValueError, match="mean 'on_raw_price_update'"):
        EventDispatcher().event(on_raw_prices_update)
    with pytest.raises(ValueError, match="'xyz' is not a Scrydex event.$"):
        EventDispatcher().event("xyz")(on_raw_prices_update)


def test_a_misspelled_method_is_refused():
    class Client:
        async def on_price_updates(self, event): ...

    with pytest.raises(ValueError, match="mean 'on_price_update'"):
        EventDispatcher().collect(Client())


def test_a_handler_must_be_awaitable_and_take_its_event():
    def plain(event): ...
    async def none(): ...
    async def one(event): ...
    async def two(event, more): ...
    async def many(*events): ...

    handlers = EventDispatcher()
    with pytest.raises(TypeError, match="'plain' must be an async def"):
        handlers.add("on_event", plain)
    for name, callback in (
        ("on_event", none), ("on_event", two), ("on_ready", one),
    ):
        with pytest.raises(ValueError, match="cannot handle"):
            handlers.add(name, callback)
    assert len(handlers) == 0

    handlers.add("on_event", many)
    handlers.add("on_ready", many)
    assert len(handlers) == 2


def test_a_client_for_one_game_takes_no_game_filter():
    async def on_event(event): ...

    with pytest.raises(ValueError, match="scoped to pokemon"):
        EventDispatcher(TCG.POKEMON).event(tcg=TCG.MTG)(on_event)


def test_registering_returns_the_handler():
    async def on_event(event): ...

    handlers = EventDispatcher()
    assert handlers.event(on_event) is on_event
    assert handlers.event()(on_event) is on_event
    assert handlers.event("on_price_update")(on_event) is on_event


# ── Dispatch ─────────────────────────────────────────────────────────────────

async def test_handlers_run_from_specific_to_general_in_order():
    handlers, ran = EventDispatcher(), []

    def handler(label):
        async def callback(event):
            ran.append(label)
        return callback

    for name in ("on_event", "on_price_update", "on_raw_price_update",
                 "on_graded_price_update", "on_pop_report_update"):
        handlers.add(name, handler(name))
        handlers.add(name, handler(f"{name} 2"))
    await handlers.dispatch(parse_event(delivery(RAW_PRICES)))
    assert ran == [
        "on_raw_price_update", "on_raw_price_update 2",
        "on_price_update", "on_price_update 2",
        "on_event", "on_event 2",
    ]


async def test_methods_named_after_an_event_are_handlers():
    class Client:
        on_colour = None

        def __init__(self):
            self.got = []

        async def on_ready(self):
            self.got.append("ready")

        async def on_event(self, event):
            self.got.append(event.name)

    client, handlers = Client(), EventDispatcher()
    handlers.collect(client)
    await handlers.dispatch(READY)
    assert client.got == ["ready", "ready"]


async def test_filters_choose_and_narrow():
    handlers, got = EventDispatcher(), []

    async def keep(event):
        got.append((event.tcg, getattr(event, "expansion_ids", None)))

    handlers.add("on_event", keep, tcg=TCG.MTG)
    handlers.add("on_event", keep, expansion_ids="me1")
    handlers.add("on_event", keep, expansion_ids=["me2", "me3"])
    handlers.add("on_event", keep, expansion_ids=[])
    handlers.add("on_event", keep)

    event = parse_event(delivery(POP_REPORTS, "me1", "me2", "me3"))
    await handlers.dispatch(event)
    # The last handler still sees the whole event.
    assert got == [
        (TCG.POKEMON, ["me1"]),
        (TCG.POKEMON, ["me2", "me3"]),
        (TCG.POKEMON, ["me1", "me2", "me3"]),
    ]

    got.clear()
    await handlers.dispatch(READY)
    assert got == [(None, None)]


async def test_a_handler_that_raises_does_not_stop_the_others(caplog):
    handlers, ran = EventDispatcher(), []

    async def broken(event):
        raise RuntimeError("mine")

    async def fine(event):
        ran.append(event.id)

    handlers.add("on_event", broken)
    handlers.add("on_event", fine)
    await handlers.dispatch(parse_event(delivery(id="evt_7")))
    assert ran == ["evt_7"]
    assert "'broken' raised on event evt_7" in caplog.text


async def test_a_handler_whose_own_task_was_cancelled_stops_no_other(caplog):
    ran, handlers = [], EventDispatcher()

    @handlers.event
    async def on_event(event):
        task = asyncio.create_task(asyncio.sleep(5))
        task.cancel()
        await task

    @handlers.event("on_event")
    async def after(event):
        ran.append(event.id)

    await handlers.dispatch(parse_event(delivery()))
    assert ran == ["evt_1"]
    assert "'on_event' raised" in caplog.text


async def test_cancelling_a_dispatch_ends_it():
    handlers = EventDispatcher()

    @handlers.event
    async def on_event(event):
        await asyncio.sleep(5)

    task = asyncio.create_task(handlers.dispatch(parse_event(delivery())))
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_an_event_that_does_not_match_calls_no_handler():
    called = []

    async def record(event): called.append(event)

    handlers = EventDispatcher()
    handlers.add("on_price_update", record, tcg=TCG.MTG)
    handlers.add("on_price_update", record, expansion_ids="base2")
    await handlers.dispatch(parse_event(delivery(RAW_PRICES, "base1")))
    assert called == []


async def test_expansions_given_once_are_kept_for_every_event():
    called = []

    async def record(event): called.append(event.expansion_ids)

    handlers = EventDispatcher()
    handlers.add("on_price_update", record, expansion_ids=iter(["base1"]))
    for _ in range(2):
        await handlers.dispatch(parse_event(delivery(RAW_PRICES, "base1")))
    assert called == [["base1"]] * 2


@pytest.mark.parametrize("name, takes", [
    ("on_ready", "no argument$"), ("on_event", "one argument: the event$"),
])
def test_a_refused_handler_is_told_what_it_must_take(name: str, takes: str):
    async def two(event, more): ...

    with pytest.raises(ValueError, match=takes):
        EventDispatcher().add(name, two)
