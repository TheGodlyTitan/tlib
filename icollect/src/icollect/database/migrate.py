from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

LOG = logging.getLogger(__name__)


async def run_migrations(root: Path) -> None:
    """
    Apply any pending Alembic migrations, bringing the database schema
    up to date with the latest revision.

    Runs `alembic upgrade head` as a subprocess, mirroring exactly how
    it works when run manually from the CLI — avoids event-loop
    conflicts between Alembic's own async bridging and the bot's
    already-running loop.

    Parameters
    ----------
    root : `Path`
        The project root, used as the subprocess's working directory.
    """
    LOG.debug("Running database migrations...")

    process = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "alembic", "upgrade", "head",
        cwd=str(root),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    stdout, _ = await process.communicate()

    output = stdout.decode(errors="replace")
    for line in output.splitlines():
        LOG.debug("alembic: %s", line)

    if process.returncode != 0:
        raise RuntimeError(f"alembic upgrade head failed (exit {process.returncode})")

    LOG.debug("Database migrations up to date.")