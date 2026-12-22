"""The restart row, end to end.

    | A cached response survives a process restart | replay |

``tests/unit/test_cache_processes.py`` proves this of the cache: a record
written by one interpreter is readable by the next. This proves it of the
SDK, which is the tier the coverage table names: the response is a real one
out of the corpus, the reader is a whole ``Scrydex`` client, and the process
that wrote the database is gone before the one that reads it starts.

The child never loads ``conftest.py``, so the autouse network block does
not reach it. What keeps it offline is the transport it is given, which
raises on anything handed to it — the same approach, and the same reasoning,
as the cache's own process tests.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

READER = """
import asyncio
import sys

import httpx

from scrydex import Scrydex
from scrydex.cache import CacheConfig


class Refusing(httpx.AsyncBaseTransport):
    async def handle_async_request(self, request):
        raise AssertionError(f"the child sent {request.method} {request.url}")


async def main() -> None:
    client = Scrydex(
        "SENTINEL-KEY-DO-NOT-PRINT",
        "replay-team",
        plan="starter",
        cache=CacheConfig(path=sys.argv[1]),
        transport=Refusing(),
    )
    try:
        card = await client.pokemon.cards.get("me2-125", fallback=False)
        page = await client.pokemon.expansions.all(language="en")
    finally:
        await client.close()
    print(card.id, card.name, page.total_count, len(page.data), sep="|")


asyncio.run(main())
"""


def test_a_corpus_response_survives_into_another_process(
    replay_db: Path,
) -> None:
    """The database is on disk and this interpreter is not what reads it."""
    finished = subprocess.run(
        [sys.executable, "-c", READER, str(replay_db)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert finished.returncode == 0, finished.stderr
    assert finished.stdout.strip().splitlines()[-1] == (
        "me2-125|Mega Charizard X ex|226|100"
    )
    # The credential is passed to the child and must not come back out.
    assert "SENTINEL-KEY-DO-NOT-PRINT" not in finished.stdout
    assert "SENTINEL-KEY-DO-NOT-PRINT" not in finished.stderr
