"""What both SDKs are asked to do, run as a script by each of them.

Prints one JSON object per step: what it returned or raised, and the billed
requests it made. Only names that both SDKs have are used, and nothing here
may import the test support of either.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Any
from datetime import timedelta
from urllib.request import Request, urlopen
import asyncio
import hashlib
import hmac
import json
import sys
import time

from pydantic import BaseModel

from scrydex import ScrydexConfig
from scrydex.pokemon import Language, ListingSort, PokemonClient, Rarity
from scrydex.query import any_of, contains, exact, gte, missing

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable


CARD_ID      = "me1-1"
EXPANSION_ID = "me1"


class Scenario:
    """Runs steps against one server and prints what each one did."""

    def __init__(self, base_url: str, db_path: str) -> None:
        self.base_url = base_url
        self.db_path  = db_path

    def client(self, plan: str | None = "growth", **config: Any) -> Any:
        """Return a client whose database lasts from step to step."""
        storage = config.pop("storage", {})
        if storage.get("enabled", True):
            storage = {"db_path": self.db_path, **storage}
        return PokemonClient(ScrydexConfig(
            api_key = "parity-key",
            team_id = "parity-team",
            plan    = plan,
            http    = {"base_url": self.base_url, "max_retries": 0},
            storage = storage,
            **config,
        ))

    def control(self, action: str, body: Any = None) -> Any:
        """Ask the test server something the API does not serve."""
        request = Request(
            f"{self.base_url}/_parity/{action}",
            data=json.dumps(body).encode(),
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def change(self, path: str, **changes: Any) -> None:
        """Change fields of the record that the API answers at a path."""
        self.control("change", {"path": path, "changes": changes})

    async def step(
        self, name: str, call: Callable[[], Awaitable[Any]],
    ) -> None:
        """Run one call and print its outcome."""
        try:
            outcome = {"returned": plain(await call())}
        except Exception as exc:
            outcome = {"raised": type(exc).__name__, "message": str(exc)}
        requests = self.control("requests")
        print(json.dumps({"step": name, "requests": requests, **outcome}))


def plain(value: Any) -> Any:
    """Return a result as JSON, without the times it was fetched at."""
    if isinstance(value, BaseModel):
        return plain(value.model_dump(mode="json"))
    if isinstance(value, dict):
        return {
            str(key): plain(item)
            for key, item in value.items()
            if key != "fetched_at"
        }
    if isinstance(value, list | tuple):
        return [plain(item) for item in value]
    return value


async def collect(records: AsyncIterator[Any], stop: int = 0) -> list[Any]:
    """Return the records, abandoning the walk after `stop` of them."""
    found = []
    async for record in records:
        found.append(record)
        if len(found) == stop:
            break
    return found


async def reads(run: Scenario) -> None:
    """Read single records and whole collections."""
    async with run.client(plan=None) as client:
        await run.step("plan", lambda: as_value(str(client.plan)))
        await run.step("usage", client.account.get_usage)
        await run.step(
            "outside the plan",
            lambda: client.get_card(CARD_ID, pop_reports=True),
        )

    async with run.client() as client:
        await run.step("card", lambda: client.get_card(CARD_ID))
        await run.step("card again", lambda: client.get_card(
            CARD_ID, raw_prices=True, graded_prices=True, pop_reports=True,
        ))
        await run.step(
            "its expansion", lambda: client.get_expansion(EXPANSION_ID),
        )
        await run.step("missing card", lambda: client.get_card("nope"))
        await run.step("other expansion", lambda: client.get_expansion("me2"))
        await run.step(
            "bad limit", lambda: collect(client.get_all_cards(limit=0)),
        )
        await run.step(
            "abandoned walk", lambda: collect(client.get_all_cards(), 5),
        )
        await run.step(
            "limited walk", lambda: collect(client.get_all_cards(limit=101)),
        )
        await run.step("whole walk", lambda: collect(client.get_all_cards()))
        await run.step("walk again", lambda: collect(client.get_all_cards()))
        await run.step(
            "walk with prices",
            lambda: collect(client.get_all_cards(raw_prices=True)),
        )
        await run.step(
            "expansion cards",
            lambda: client.get_expansion_cards(EXPANSION_ID),
        )
        await run.step(
            "expansion cards again",
            lambda: client.get_expansion_cards(EXPANSION_ID, limit=3),
        )
        await run.step(
            "missing expansion", lambda: client.get_expansion_cards("nope"),
        )
        await run.step(
            "expansions", lambda: collect(client.get_all_expansions()),
        )
        await run.step(
            "expansions again", lambda: collect(client.get_all_expansions()),
        )
        await run.step("rows held", lambda: rows_held(client))

    async with run.client() as client:
        await run.step("card from disk", lambda: client.get_card(CARD_ID))
        await run.step(
            "walk from disk", lambda: collect(client.get_all_cards()),
        )


async def failures(run: Scenario) -> None:
    """Read what the API refuses, or answers badly."""
    async with run.client() as client:
        for status in (400, 401, 402, 403, 404, 429, 500):
            await run.step(
                f"status {status}",
                lambda status=status: client.get_card(f"status-{status}"),
            )
        await run.step("rejected record", lambda: client.get_card("nameless"))
        await run.step("rejected again", lambda: client.get_card("nameless"))
        await run.step("a stored card", lambda: client.get_card("priced"))

    run.change("/pokemon/v1/cards/priced", name="Changed")
    await asyncio.sleep(0.3)
    async with run.client(storage={"entity_ttl": 0.2}) as client:
        await run.step("an expired row", lambda: client.get_card("priced"))


async def searched(results: Any) -> dict[str, Any]:
    """Return the matches of a search, and what it says of itself."""
    found = await results.to_list()
    return {
        "ids":         [record.id for record in found],
        "source":      str(results.source),
        "total_count": results.total_count,
        "complete":    results.complete,
        "dated":       results.as_of is not None,
    }


async def searches(run: Scenario) -> None:
    """Search the API and the database."""
    held = {"expansion.id": exact("me1")}
    async with run.client() as client:
        cards      = client.search_cards
        expansions = client.search_expansions
        terms      = {
            "name":   contains("a b"),
            "hp":     gte(10),
            "rarity": Rarity.RARE,
        }
        steps: dict[str, Callable[[], Any]] = {
            "several terms":    lambda: cards(**terms),
            "again":            lambda: cards(**terms),
            "api, limit 1":     lambda: cards(name="x", limit=1),
            "api, limit 101":   lambda: cards(name="x", limit=101),
            "api, limit all":   lambda: cards(name="x", limit=150),
            "bought, unswept":  lambda: cards(**held),
            "local, partial":   lambda: cards(local=True, **held),
            "api expansions":   lambda: expansions(id=exact("me1")),
        }
        for name, search in steps.items():
            await run.step(name, lambda search=search: searched(search()))

        await run.step(
            "expansion", lambda: client.get_expansion_cards("me1"),
        )
        await run.step("sets", lambda: collect(client.get_all_expansions()))

        steps = {
            "routed local":      lambda: cards(**held),
            "routed, limit":     lambda: cards(limit=2, **held),
            "routed, forced":    lambda: cards(local=False, **held),
            "routed, loose":     lambda: cards(name=contains("a"), **held),
            "local nested":      lambda: cards(
                local=True, expansion={"id": "me1"}, name=missing(),
            ),
            "local only":        lambda: cards(
                supertype=any_of("Pok", "Trainer"), limit=3,
            ),
            "local only, forced": lambda: cards(
                local=False, name=any_of("a"),
            ),
            "routed expansions": lambda: expansions(id=exact("me1")),
            "local expansions":  lambda: expansions(local=True, id="me1"),
            "unknown field":     lambda: cards(nmae="x"),
            "no condition":      lambda: cards(),
            "null":              lambda: cards(name=None),
            "two lists":         lambda: cards(**{"variants.prices": "x"}),
            "bad limit":         lambda: cards(name="x", limit=0),
        }
        for name, search in steps.items():
            await run.step(name, lambda search=search: searched(search()))


async def events(run: Scenario) -> None:
    """Take deliveries, and read what they made stale."""
    async with run.client(webhook={"secret": "parity-secret"}) as client:
        called = []

        @client.event
        async def on_event(event: Any) -> None:
            called.append(["on_event", event.name])

        @client.event("on_price_update", expansion_ids=[EXPANSION_ID])
        async def prices(event: Any) -> None:
            called.append(["prices", event.type, event.expansion_ids])

        async def deliver(name: str, *expansion_ids: str) -> list[Any]:
            called.clear()
            data = {"expansion_ids": list(expansion_ids)}
            body = json.dumps({"id": "evt", "name": name, "data": data})
            await client.dispatch(
                client.parse(body.encode(), signed(body.encode())),
            )
            return called

        await run.step("buy", lambda: client.get_card(CARD_ID))
        for name in (
            "pokemon.expansions.pop_reports.updated",
            "pokemon.expansions.prices.raw_updated",
            "lorcana.expansions.prices.graded_updated",
            "pokemon.cards.created",
        ):
            await run.step(
                name, lambda name=name: deliver(name, EXPANSION_ID, "other"),
            )
        await run.step("forged", lambda: as_value(
            client.parse(b"{}", signed(b"{} ")),
        ))
        await run.step("not an event", lambda: as_value(
            client.parse(b"{}", signed(b"{}")),
        ))
        await run.step("graded prices", lambda: client.get_card(
            CARD_ID, graded_prices=True,
        ))
        run.change(f"/pokemon/v1/cards/{CARD_ID}", name="Changed")
        await run.step("raw prices", lambda: client.get_card(
            CARD_ID, raw_prices=True,
        ))


async def syncs(run: Scenario) -> None:
    """Buy again, by record, expansion, language and catalogue."""
    day     = timedelta(days=1)
    nothing = timedelta(0)
    async with run.client() as client:
        calls: dict[str, Callable[[], Any]] = {
            "a card":            lambda: client.sync_cards(card_id=CARD_ID),
            "a card, fresh":     lambda: client.sync_cards(
                card_id=CARD_ID, max_age=day,
            ),
            "a card, old":       lambda: client.sync_cards(
                card_id=CARD_ID, max_age=nothing, raw_prices=True,
            ),
            "missing card":      lambda: client.sync_cards(card_id="nope"),
            "both":              lambda: client.sync_cards(
                card_id=CARD_ID, expansion_id=EXPANSION_ID,
            ),
            "one expansion":     lambda: client.sync_catalog(
                expansion_id=EXPANSION_ID,
            ),
            "missing expansion": lambda: client.sync_catalog(
                expansion_id="nope",
            ),
            "japanese":          lambda: client.sync_catalog(language="ja"),
            "japanese, fresh":   lambda: client.sync_catalog(
                language=Language.JAPANESE, max_age=day,
            ),
            "french":            lambda: client.sync_cards(language="FR"),
            "everything":        lambda: client.sync_catalog(max_age=day),
            "product":           lambda: client.get_product("p1"),
            "products":          lambda: collect(client.get_all_products()),
            "some products":     lambda: client.get_expansion_products("me1"),
            "product search":    lambda: searched(
                client.search_products(name="x"),
            ),
            "local products":    lambda: searched(
                client.search_products(id=exact("p7"), local=True),
            ),
            "rows held":         lambda: rows_held(client),
            "no listings":       lambda: client.get_listings(CARD_ID),
            "listings":          lambda: client.discover_listings(
                CARD_ID, ListingSort.CHEAPEST, 101,
            ),
            "refresh":           lambda: client.refresh_listings(),
            "refresh, fresh":    lambda: client.refresh_listings(max_age=day),
            "bad n":             lambda: client.discover_listings(
                CARD_ID, n=0,
            ),
            "bad cap":           lambda: client.refresh_listings(
                max_snapshots=0,
            ),
        }
        for name, call in calls.items():
            await run.step(name, call)

        snapshot = await client.get_listings(CARD_ID, ListingSort.CHEAPEST)
        await run.step("snapshot", lambda: as_value(
            [snapshot.params, snapshot.data],
        ))

    async with run.client(storage={"enabled": False}) as client:
        await run.step("nowhere to sync", client.sync_cards)
        await run.step(
            "nowhere to list", lambda: client.discover_listings(CARD_ID),
        )


def signed(body: bytes) -> dict[str, str]:
    """Return the headers of a delivery."""
    now    = str(int(time.time()))
    digest = hmac.new(
        b"parity-secret", now.encode() + b"." + body, hashlib.sha256,
    ).hexdigest()
    return {"X-Scrydex-Signature": f"t={now},v1={digest}"}


async def as_value(value: Any) -> Any:
    """Return a value from an awaitable."""
    return value


async def rows_held(client: Any) -> dict[str, Any]:
    """Return how many rows each table holds, and which reads were whole."""
    stats = await client.storage.stats()
    return {
        "tables": {name: held[0] for name, held in stats.entities.items()},
        "coverage": sorted(
            [entry.tcg, entry.resource, entry.expansion_id,
             entry.record_count, sorted(entry.features)]
            for entry in await client.storage.coverage()
        ),
    }


async def main() -> None:
    """Run the scenario the command line names."""
    name, base_url, db_path = sys.argv[1:]
    await globals()[name](Scenario(base_url, db_path))


if __name__ == "__main__":
    asyncio.run(main())
