from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from scrydex import PokemonClient

from support.cases import with_includes
from support.fake_api import FakeAPI
from support.payloads import payload

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from pathlib import Path
    from typing import Any


CARD      = with_includes(payload("card"))
EXPANSION = payload("card")["expansion"]


def cards(count: int, start: int = 0) -> list[dict[str, Any]]:
    """Return distinct cards of one expansion, in order."""
    return [
        {**CARD, "id": f"card-{n:04}", "expansion_sort_order": n}
        for n in range(start, start + count)
    ]


async def buy(client: PokemonClient, id: str) -> None:
    """Buy a card, whatever is held."""
    cards   = client._cards
    request = cards._api.record_request(id, cards.INCLUDE)
    await client._runtime.fetcher.buy(request, (), cards._repository)


@pytest.fixture
def api() -> FakeAPI:
    """A game with 250 cards in one expansion, and 101 expansions."""
    base = "/pokemon/v1"
    held = cards(250)
    return FakeAPI({
        f"{base}/cards": held,
        f"{base}/cards/{CARD["id"]}": CARD,
        f"{base}/expansions": [
            {**EXPANSION, "id": f"set-{n:03}"} for n in range(101)
        ],
        f"{base}/expansions/{EXPANSION["id"]}": EXPANSION,
        f"{base}/expansions/{EXPANSION["id"]}/cards": list(held),
    })


@pytest.fixture
async def open_client(
    api: FakeAPI, tmp_path: Path,
) -> AsyncIterator[Callable[..., PokemonClient]]:
    """Open clients that share one database file, and close them all."""
    opened: list[PokemonClient] = []

    def open_client(**config: Any) -> PokemonClient:
        config = {"storage": {"db_path": tmp_path / "shared.db"}, **config}
        opened.append(api.client(PokemonClient, **config))
        return opened[-1]

    yield open_client
    for client in opened:
        await client.close()


@pytest.fixture
async def client(api: FakeAPI) -> AsyncIterator[PokemonClient]:
    """A client of that game, on the Growth plan."""
    client = api.client(PokemonClient)
    yield client
    await client.close()
