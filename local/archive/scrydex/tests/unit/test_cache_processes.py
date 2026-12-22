"""Exit criteria 1 and 6: a restarted process, and two writing at once.

The only tests in the suite that spawn an interpreter, kept in their own
module so the cost is easy to see and easy to deselect. Nothing here opens
a socket: the parent reads with ``sqlite3``, and the children are separate
interpreters that never load ``conftest.py``, so the autouse network block
does not reach them — what keeps them offline is that they import only
``scrydex.cache``, which pulls in ``errors`` and nothing else. No httpx, no
``ScrydexConfig``, no ``.env`` read, no socket.

One spawn proves criterion 1 and two prove criterion 6. Record counts are
small on purpose — the spawn is the expensive part, not the writing.
"""

from __future__ import annotations

import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from scrydex_v1.cache import CacheConfig, CacheManager, CacheTier

pytestmark = pytest.mark.anyio

# The child writes through CacheManager rather than opening SQLite itself:
# anything less proves that sqlite3 works, not that the cache does.
_WRITER = """
import asyncio
import sys
import time

from scrydex.cache import CacheConfig, CacheManager, CacheTier

path, prefix, count = sys.argv[1], sys.argv[2], int(sys.argv[3])
gated = len(sys.argv) > 4


async def main() -> None:
    async with CacheManager(CacheConfig(path=path)) as manager:
        if gated:
            # The rendezvous. Imports and the connect are already paid for;
            # the parent releases both children together, so the write loops
            # overlap by construction rather than by luck.
            print("ready", flush=True)
            sys.stdin.readline()
        started = time.time()
        for index in range(count):
            await manager.set(
                f"pokemon/cards/{prefix}-{index}",
                {"id": f"{prefix}-{index}"},
                tier=CacheTier.LONG,
            )
        # The write window, for the parent to check against the other child's.
        print(started, time.time())


asyncio.run(main())
"""


def _writer(path: Path, prefix: str, count: int, *, gated: bool = False) -> list[str]:
    """The command line of a throwaway interpreter that writes ``count`` records.

    ``gated`` makes the child announce itself and wait on stdin before it
    writes; a lone writer leaves it off and never waits.
    """
    command = [sys.executable, "-c", _WRITER, str(path), prefix, str(count)]
    return [*command, "gated"] if gated else command


async def test_a_second_manager_on_the_same_path_reads_the_record_back(
    cache_db: Path,
) -> None:
    """Step 4.6.1: closing the manager does not take the record with it."""
    async with CacheManager(CacheConfig(path=cache_db)) as writer:
        await writer.set("pokemon/cards/sv1-1", {"id": "sv1-1"}, tier=CacheTier.LONG)

    async with CacheManager(CacheConfig(path=cache_db)) as reader:
        assert await reader.get("pokemon/cards/sv1-1") == {"id": "sv1-1"}


async def test_a_record_written_by_another_process_survives_its_exit(
    cache_db: Path,
) -> None:
    """Step 4.6.2, exit criterion 1: the writer is gone before the read."""
    finished = subprocess.run(
        _writer(cache_db, "restart", 1),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert finished.returncode == 0, finished.stderr

    async with CacheManager(CacheConfig(path=cache_db)) as reader:
        assert await reader.get("pokemon/cards/restart-0") == {"id": "restart-0"}


def test_two_processes_writing_at_once_do_not_corrupt_the_file(
    cache_db: Path,
) -> None:
    """Step 4.6.3, exit criterion 6: WAL plus the busy timeout, exercised.

    Both children are spawned before either is waited on, and neither
    writes until both say they are connected and the parent releases them.
    Without that rendezvous the two write windows need not overlap — each
    child spends most of its life importing — and the test would pass having
    proved nothing. The gate opens as soon as the slower child is up, so it
    costs no wall time.

    The overlap is then asserted rather than assumed: each child reports the
    window it spent writing in, and a run where one window closed before the
    other opened fails as not having tested anything.
    """
    each = 25
    children = [
        subprocess.Popen(
            _writer(cache_db, prefix, each, gated=True),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for prefix in ("alpha", "beta")
    ]
    for child in children:  # both booted, both connected, neither writing
        assert child.stdout.readline().strip() == "ready"
    for child in children:
        child.stdin.write("go\n")
        child.stdin.flush()

    windows = []
    for child in children:
        reported, errors = child.communicate(timeout=60)
        assert child.returncode == 0, errors
        windows.append(tuple(float(value) for value in reported.split()))

    (alpha, beta) = windows
    assert min(alpha[1], beta[1]) > max(alpha[0], beta[0]), (
        f"the write windows did not overlap, so nothing was tested: {windows}"
    )

    connection = sqlite3.connect(cache_db)
    try:
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        counted = connection.execute("SELECT COUNT(*) FROM scrydex_records")
        assert counted.fetchone() == (2 * each,)
    finally:
        connection.close()
