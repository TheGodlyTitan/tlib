"""Tasks that want one answer share it, and whatever goes wrong with it."""
from __future__ import annotations
from typing import TYPE_CHECKING, Any
from datetime import timedelta
from urllib.parse import urlsplit
import asyncio
import gc
import logging
import weakref

import pytest

from scrydex import (
    APIError,
    AuthenticationError,
    ModelValidationError,
    NotFoundError,
    PlanAccessError,
    PokemonClient,
    ScrydexException,
    StorageError,
)
from scrydex.events import parse_event
from scrydex.utils import SharedCalls

from support.deliveries import RAW_PRICES, delivery
from support.fake_api import USAGE_PATH, FakeAPI

from .conftest import CARD, EXPANSION, cards

if TYPE_CHECKING:
    from collections.abc import Callable


CARD_ID = CARD["id"]
SET_ID  = EXPANSION["id"]
RECORD  = f"/pokemon/v1/cards/{CARD_ID}"
CARDS   = "/pokemon/v1/cards"
DAY     = timedelta(days=1)


class Gate:
    """Holds billed requests back until a test lets them go.

    Attributes
    ----------
    sent : `list[str]`
        The path of each, also of one that is dropped before its answer.
    """

    def __init__(self, api: FakeAPI, patch: pytest.MonkeyPatch) -> None:
        self.arrived = asyncio.Event()
        self.open    = asyncio.Event()
        self.sent: list[str] = []
        send         = api.transport.send

        async def held(request: Any) -> Any:
            if not request.url.endswith(USAGE_PATH):
                self.sent.append(urlsplit(request.url).path)
                self.arrived.set()
                await self.open.wait()
            return await send(request)

        patch.setattr(api.transport, "send", held)


@pytest.fixture
def gate(api: FakeAPI, monkeypatch: pytest.MonkeyPatch) -> Gate:
    return Gate(api, monkeypatch)


async def turns() -> None:
    """Let other tasks run, and the threads that read the database."""
    await asyncio.sleep(0.05)


@pytest.fixture
def stored(open_client: Callable[..., PokemonClient]) -> PokemonClient:
    """A client with a database file, which a sync needs."""
    return open_client()


def failures(results: list[Any]) -> set[type]:
    return {type(result) for result in results}


# ── A failure ────────────────────────────────────────────────────────────────

async def test_a_failed_read_is_sent_once_for_everyone_waiting(
    client: PokemonClient, api: FakeAPI,
):
    results = await asyncio.gather(
        *(client.get_card("gone") for _ in range(30)), return_exceptions=True,
    )
    assert failures(results) == {NotFoundError}
    assert len(api.requests) == 1

    # Nobody was waiting for this one.
    with pytest.raises(NotFoundError):
        await client.get_card("gone")
    assert len(api.requests) == 2


async def test_a_failure_is_not_kept():
    calls = SharedCalls()
    kept: list[weakref.ref[Exception]] = []

    class Failure(Exception):
        """One that can be referred to weakly."""

    async def find() -> None:
        return None

    async def fail() -> None:
        raise Failure

    async def ask() -> None:
        try:
            await calls.run("key", find, fail)
        except Failure as exc:
            kept.append(weakref.ref(exc))

    # Reference counts alone must free it.
    gc.disable()
    try:
        await ask()
        await asyncio.sleep(0)
        assert kept[0]() is None
        assert not calls._entries
    finally:
        gc.enable()


async def test_a_failed_page_is_sent_once_for_everyone_waiting(
    client: PokemonClient, api: FakeAPI,
):
    del api.served[CARDS]
    results = await asyncio.gather(
        *(anext(client.get_all_cards()) for _ in range(30)),
        return_exceptions=True,
    )
    assert all(isinstance(result, APIError) for result in results)
    assert len(api.requests) == 1


async def test_a_refused_key_is_sent_once_for_everyone_waiting(
    api: FakeAPI, monkeypatch: pytest.MonkeyPatch,
):
    async def refuse(request: Any) -> Any:
        api.usage_reads += 1
        # Long enough for all of them to have looked in storage first.
        await asyncio.sleep(0.3)
        return api._answer(request, 401, {"error": "bad key"})

    monkeypatch.setattr(api.transport, "send", refuse)
    client = api.client(PokemonClient, plan=None)
    try:
        results = await asyncio.gather(
            *(client.get_card(f"card-{n}") for n in range(30)),
            return_exceptions=True,
        )
    finally:
        await client.close()
    assert failures(results) == {AuthenticationError}
    assert api.usage_reads == 1


# ── What concerns one task alone ─────────────────────────────────────────────

async def test_a_plan_refuses_only_the_task_that_asked_for_more(
    api: FakeAPI, open_client: Callable[..., PokemonClient],
):
    client = open_client(plan="starter")
    results = await asyncio.gather(
        client.get_card(CARD_ID, graded_prices=True),
        client.get_card(CARD_ID),
        client.get_card(CARD_ID),
        return_exceptions=True,
    )
    assert isinstance(results[0], PlanAccessError)
    assert [card.id for card in results[1:]] == [CARD_ID] * 2
    assert api.paths == [RECORD]


@pytest.mark.parametrize("first", ["read", "sync"])
async def test_a_record_the_models_reject_fails_only_the_read(
    stored: PokemonClient, api: FakeAPI, gate: Gate, first: str,
):
    api.served[RECORD] = {**CARD, "name": 5}
    calls = {
        "read": lambda: stored.get_card(CARD_ID),
        "sync": lambda: stored.sync_cards(card_id=CARD_ID, max_age=DAY),
    }
    tasks = {first: asyncio.create_task(calls.pop(first)())}
    await gate.arrived.wait()
    for name, call in calls.items():
        tasks[name] = asyncio.create_task(call())
    await turns()
    gate.open.set()
    await asyncio.wait(tasks.values())
    assert isinstance(tasks["read"].exception(), ModelValidationError)
    # The row is written, whichever of them bought it.
    assert tasks["sync"].result() == (first == "sync")
    assert gate.sent == [RECORD]


async def test_a_record_that_is_no_row_fails_every_sync_and_no_read(
    stored: PokemonClient, api: FakeAPI, gate: Gate,
):
    api.served[RECORD] = {**CARD, "id": "\ud800"}
    def sync() -> Any:
        return stored.sync_cards(card_id=CARD_ID, max_age=DAY)

    tasks = [asyncio.create_task(sync())]
    await gate.arrived.wait()
    tasks += [
        asyncio.create_task(sync()),
        asyncio.create_task(stored.get_card(CARD_ID)),
    ]
    await turns()
    gate.open.set()
    results = await asyncio.gather(*tasks, return_exceptions=True)
    assert [type(result) for result in results[:2]] == [StorageError] * 2
    assert results[2].name == CARD["name"]
    assert gate.sent == [RECORD]


async def test_a_task_that_waits_does_not_take_an_answer_an_event_overtook(
    client: PokemonClient, api: FakeAPI, gate: Gate,
):
    first = asyncio.create_task(client.get_card(CARD_ID))
    await gate.arrived.wait()
    await client.dispatch(parse_event(delivery(RAW_PRICES, SET_ID)))
    second = asyncio.create_task(client.get_card(CARD_ID, raw_prices=True))
    await turns()
    gate.open.set()
    await asyncio.gather(first, second)
    assert api.paths == [RECORD, RECORD]


async def test_each_task_gets_a_card_of_its_own(client: PokemonClient):
    one, two = await asyncio.gather(
        client.get_card(CARD_ID), client.get_card(CARD_ID),
    )
    assert one == two
    assert one is not two


# ── A cancellation ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("cancelled", [0, 1])
async def test_a_cancelled_task_leaves_the_others_their_answer(
    client: PokemonClient, api: FakeAPI, gate: Gate, cancelled: int,
):
    tasks = [asyncio.create_task(client.get_card(CARD_ID)) for _ in range(3)]
    await gate.arrived.wait()
    await turns()
    tasks[cancelled].cancel()
    await turns()
    assert tasks.pop(cancelled).cancelled()
    gate.open.set()
    assert [(await task).id for task in tasks] == [CARD_ID] * 2
    assert gate.sent == [RECORD]


async def test_a_request_is_kept_for_a_task_that_is_still_looking(
    client:      PokemonClient,
    api:         FakeAPI,
    gate:        Gate,
    monkeypatch: pytest.MonkeyPatch,
):
    first = asyncio.create_task(client.get_card(CARD_ID))
    await gate.arrived.wait()

    fetcher = client._runtime.fetcher
    find    = fetcher.find
    looking = asyncio.Event()
    go_on   = asyncio.Event()

    async def slow(request: Any) -> Any:
        looking.set()
        await go_on.wait()
        return await find(request)

    monkeypatch.setattr(fetcher, "find", slow)
    # One is looking, and one waits for its turn to.
    others = [asyncio.create_task(client.get_card(CARD_ID)) for _ in "ab"]
    await looking.wait()
    await turns()
    first.cancel()
    await asyncio.wait({first})
    others.pop(0).cancel()
    await turns()
    go_on.set()
    await turns()
    gate.open.set()
    assert (await others[0]).id == CARD_ID
    assert gate.sent == [RECORD]


async def test_a_request_nobody_waits_for_is_dropped(
    client: PokemonClient, api: FakeAPI, gate: Gate,
):
    tasks = [asyncio.create_task(client.get_card(CARD_ID)) for _ in range(3)]
    await gate.arrived.wait()
    await turns()
    for task in tasks:
        task.cancel()
    await asyncio.wait(tasks)
    # The request they shared has ended too.
    assert asyncio.all_tasks() == {asyncio.current_task()}
    assert gate.sent == [RECORD]
    assert api.paths == []

    gate.open.set()
    assert (await client.get_card(CARD_ID)).id == CARD_ID
    assert api.paths == [RECORD]


async def test_a_task_that_comes_while_a_request_is_dropped_sends_its_own(
    client:      PokemonClient,
    gate:        Gate,
    monkeypatch: pytest.MonkeyPatch,
):
    wait    = gate.open.wait
    ending  = asyncio.Event()
    let_end = asyncio.Event()

    async def slow_to_end() -> bool:
        try:
            return await wait()
        except asyncio.CancelledError:
            ending.set()
            await let_end.wait()
            raise

    monkeypatch.setattr(gate.open, "wait", slow_to_end)
    dropped = asyncio.create_task(client.get_card(CARD_ID))
    await gate.arrived.wait()
    dropped.cancel()
    await ending.wait()
    late = asyncio.create_task(client.get_card(CARD_ID))
    await turns()
    assert gate.sent == [RECORD]
    let_end.set()
    gate.open.set()
    assert (await late).id == CARD_ID
    assert dropped.cancelled()
    assert gate.sent == [RECORD] * 2


@pytest.mark.parametrize("times", [1, 3])
async def test_a_cancellation_is_not_lost_when_saving_then_fails(
    client:      PokemonClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog:      pytest.LogCaptureFixture,
    times:       int,
):
    saving = asyncio.Event()

    async def failing(response: Any) -> None:
        saving.set()
        await asyncio.sleep(0.01)
        raise StorageError("the disk is full")

    async def loop() -> None:
        while True:
            try:
                await client.get_card(CARD_ID)
            except ScrydexException:
                await asyncio.sleep(0)

    monkeypatch.setattr(client._runtime.storage.responses, "upsert", failing)
    task = asyncio.create_task(loop())
    await saving.wait()
    with caplog.at_level(logging.ERROR, "scrydex"):
        for _ in range(times):
            task.cancel()
            await asyncio.sleep(0.002)
        done, _ = await asyncio.wait({task}, timeout=2)
    task.cancel()
    assert done and task.cancelled()
    assert "the disk is full" in caplog.text


# ── Syncs ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sync, pages", [
    (lambda client, **age: client.sync_cards(card_id=CARD_ID, **age), 1),
    (lambda client, **age: client.sync_cards(**age), 2),
])
async def test_syncs_with_a_max_age_at_once_buy_once(
    api:         FakeAPI,
    open_client: Callable[[], PokemonClient],
    sync:        Callable[..., Any],
    pages:       int,
):
    client = open_client()
    api.served[CARDS] = cards(150)
    written = await asyncio.gather(*(sync(client, max_age=DAY) for _ in "abc"))
    assert len(api.requests) == pages
    assert sorted(written)[:2] == [0, 0]

    # Without an age, each is asked to buy.
    api.requests.clear()
    await asyncio.gather(*(sync(client) for _ in "ab"))
    assert len(api.requests) == pages * 2


async def shrinks(api: FakeAPI, patch: pytest.MonkeyPatch) -> None:
    """Take a card away once the first page was served."""
    answer = api.transport.send

    async def send(request: Any) -> Any:
        response = await answer(request)
        if api.requests:
            api.served[CARDS] = cards(150)
        return response

    patch.setattr(api.transport, "send", send)


async def test_syncs_at_once_buy_once_though_a_record_is_no_row(
    stored: PokemonClient, api: FakeAPI,
):
    api.served[CARDS] = [*cards(149), {**CARD, "id": 5}]
    written = await asyncio.gather(
        *(stored.sync_cards(max_age=DAY) for _ in range(5)),
    )
    assert sorted(written) == [0, 0, 0, 0, 149]
    assert api.pages == [1, 2]


async def test_syncs_at_once_buy_once_though_the_collection_shrinks(
    stored: PokemonClient, api: FakeAPI, monkeypatch: pytest.MonkeyPatch,
):
    api.served[CARDS] = cards(151)
    await shrinks(api, monkeypatch)
    written = await asyncio.gather(
        *(stored.sync_cards(max_age=DAY) for _ in range(4)),
    )
    assert sorted(written) == [0, 0, 0, 150]
    assert api.pages == [1, 2]


async def test_syncs_at_once_buy_once_though_the_id_is_another(
    stored: PokemonClient, api: FakeAPI,
):
    api.served[f"{CARDS}/alias"] = CARD
    written = await asyncio.gather(*(
        stored.sync_cards(card_id="alias", max_age=DAY) for _ in range(5)
    ))
    assert sorted(written) == [0, 0, 0, 0, 1]
    assert api.paths == [f"{CARDS}/alias"]


@pytest.mark.parametrize("path, sync, read", [
    (
        RECORD,
        lambda client: client.sync_cards(card_id=CARD_ID),
        lambda client: client.get_card(CARD_ID),
    ),
    (
        CARDS,
        lambda client: client.sync_cards(),
        lambda client: anext(client.get_all_cards()),
    ),
])
async def test_a_read_takes_what_a_sync_is_buying(
    stored: PokemonClient,
    api:    FakeAPI,
    gate:   Gate,
    path:   str,
    sync:   Callable[..., Any],
    read:   Callable[..., Any],
):
    api.served[CARDS] = cards(50)
    syncing = asyncio.create_task(sync(stored))
    await gate.arrived.wait()
    reading = asyncio.create_task(read(stored))
    await turns()
    gate.open.set()
    assert (await reading).id
    assert await syncing
    assert gate.sent == [path]


async def test_a_sync_does_not_take_what_a_read_is_buying(
    stored: PokemonClient, gate: Gate,
):
    reading = asyncio.create_task(stored.get_card(CARD_ID))
    await gate.arrived.wait()
    syncing = asyncio.create_task(stored.sync_cards(card_id=CARD_ID))
    await turns()
    # Nor does it wait for it.
    assert gate.sent == [RECORD] * 2
    gate.open.set()
    assert await syncing == 1
    await reading


# ── Walks ────────────────────────────────────────────────────────────────────

async def test_walks_that_start_again_buy_each_page_once(
    client: PokemonClient, api: FakeAPI,
):
    await anext(client.get_all_cards())
    api.served[CARDS] = cards(251)
    api.requests.clear()

    async def read() -> int:
        return len([card async for card in client.get_all_cards()])

    assert await asyncio.gather(*(read() for _ in "abc")) == [251] * 3
    assert sorted(api.pages) == [1, 2, 3]


# ── Events ───────────────────────────────────────────────────────────────────

async def test_an_event_that_was_undone_hides_no_later_one(
    client: PokemonClient, gate: Gate, monkeypatch: pytest.MonkeyPatch,
):
    storage = client._runtime.storage
    event   = parse_event(delivery(RAW_PRICES, SET_ID))
    marked  = asyncio.Event()
    fail    = asyncio.Event()
    stale   = storage.coverage.mark_stale

    async def failing(*args: Any) -> None:
        marked.set()
        await fail.wait()
        raise StorageError("the disk is full")

    monkeypatch.setattr(storage.coverage, "mark_stale", failing)
    undone = asyncio.create_task(client.dispatch(event))
    await marked.wait()
    reading = asyncio.create_task(client.get_card(CARD_ID))
    await turns()
    fail.set()
    with pytest.raises(StorageError):
        await undone
    await gate.arrived.wait()

    monkeypatch.setattr(storage.coverage, "mark_stale", stale)
    await client.dispatch(event)
    gate.open.set()
    await reading
    await client.get_card(CARD_ID, raw_prices=True)
    assert gate.sent == [RECORD] * 2
