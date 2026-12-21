from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
import asyncio
import logging

if TYPE_CHECKING:
    from typing import (
        Awaitable,
        Callable,
    )


__all__ = (
    "Job",
    "JobRunner",
)


LOG = logging.getLogger(__name__)


type JobBody = Callable[[], Awaitable[None]]
"""One firing of a job."""


@dataclass(frozen=True, slots=True)
class Job:
    """
    One coroutine on a fixed interval.

    Attributes
    ----------
    name : `str`
        What the log calls it.
    interval : `float`
        Seconds between firings. Above zero.
    run : `JobBody`
        What fires. An exception is logged and the loop carries on.
    drain : `JobBody` | `None`
        What runs once on `stop`, after the loop is cancelled. `None`
        if the job has nothing buffered to write.
    on_startup : `bool`
        Whether the first firing is immediate. `False` waits one full
        interval first.
    """

    name:       str
    interval:   float
    run:        JobBody
    drain:      JobBody | None = None
    on_startup: bool = True


class JobRunner:
    """
    Runs each registered job in a task that sleeps and calls.

    A body that raises is logged and its loop carries on; only
    cancellation ends a job.
    """

    def __init__(self) -> None:
        self._jobs:  list[Job] = []
        self._tasks: list[asyncio.Task[None]] = []

    # ── Registration ──────────────────────────────────────────────────────────

    def add(self, job: Job, /) -> None:
        """Register a job to be started by the next `start`."""
        self._jobs.append(job)

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def start(self) -> None:
        """Start one task per registered job, unless already running."""
        if self._tasks:
            return

        for job in self._jobs:
            self._tasks.append(
                asyncio.create_task(self._loop(job), name=job.name),
            )
            LOG.debug(
                "Started job %r, every %.1fs.", job.name, job.interval,
            )

    async def stop(self) -> None:
        """
        Cancel every job, then run each declared drain.

        A drain that raises is logged, and the drains after it still
        run.
        """
        for task in self._tasks:
            task.cancel()

        for task in self._tasks:
            try:
                await task
            except asyncio.CancelledError:
                pass

        self._tasks.clear()

        for job in self._jobs:
            if job.drain is None:
                continue
            try:
                await job.drain()
            except Exception:
                LOG.exception("Job %r failed its final drain.", job.name)

    # ── The Loop ──────────────────────────────────────────────────────────────

    async def _loop(self, job: Job, /) -> None:
        """Sleep and call `job.run`, until cancelled."""
        if not job.on_startup:
            await asyncio.sleep(job.interval)

        while True:
            try:
                await job.run()
            except asyncio.CancelledError:
                raise
            except Exception:
                LOG.exception("Job %r raised, carrying on.", job.name)

            await asyncio.sleep(job.interval)
