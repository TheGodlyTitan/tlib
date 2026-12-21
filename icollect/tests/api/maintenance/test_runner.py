from __future__ import annotations
import asyncio
import logging

import pytest

from api.maintenance import JobRunner, Job


LOGGER = "api.maintenance.runner"


def _counter():
    """A body that records how many times it fired."""
    fired = []

    async def run() -> None:
        fired.append(1)

    return fired, run


# ── Firing ────────────────────────────────────────────────────────────────────

async def test_a_job_fires_immediately_by_default() -> None:
    fired, run = _counter()
    runner = JobRunner()
    runner.add(Job(name="counter", interval=60, run=run))

    runner.start()
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    await runner.stop()

    assert fired == [1]


async def test_on_startup_false_waits_one_interval_first() -> None:
    # What `_should_skip_startup_run` expressed on the cog, where
    # `tasks.loop` fired immediately and the first firing had to be
    # thrown away. Sleeping first says it once.
    fired, run = _counter()
    runner = JobRunner()
    runner.add(
        Job(name="counter", interval=60, run=run, on_startup=False),
    )

    runner.start()
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    await runner.stop()

    assert fired == []


async def test_starting_twice_does_not_double_the_jobs() -> None:
    fired, run = _counter()
    runner = JobRunner()
    runner.add(Job(name="counter", interval=60, run=run))

    runner.start()
    runner.start()
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    await runner.stop()

    assert fired == [1]


# ── Failures ──────────────────────────────────────────────────────────────────

async def test_a_raising_job_is_logged_and_the_loop_survives(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # The failure mode the three cogs each guarded against in their own
    # `_flush_quietly`: a loop that died on one bad write would leave
    # the buffer filling for the life of the process.
    fired = []

    async def run() -> None:
        fired.append(1)
        raise RuntimeError("the write failed")

    runner = JobRunner()
    runner.add(Job(name="angry", interval=0, run=run))

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        runner.start()
        await asyncio.sleep(0.01)
        await runner.stop()

    assert len(fired) > 1
    assert "raised, carrying on" in caplog.text


# ── Draining ──────────────────────────────────────────────────────────────────

async def test_stop_runs_the_drain_after_cancelling_the_loop() -> None:
    # What replaced `cog_unload`. The drain runs once, and only after
    # the loop is cancelled, so it is not racing a firing.
    order = []

    async def run() -> None:
        order.append("run")

    async def drain() -> None:
        order.append("drain")

    runner = JobRunner()
    runner.add(Job(name="drainer", interval=60, run=run, drain=drain))

    runner.start()
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    await runner.stop()

    assert order == ["run", "drain"]


async def test_a_job_with_no_drain_is_skipped_on_stop() -> None:
    _, run = _counter()
    runner = JobRunner()
    runner.add(Job(name="plain", interval=60, run=run))

    await runner.stop()  # nothing to cancel, nothing to drain


async def test_a_failing_drain_does_not_stop_the_ones_after_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    drained = []

    async def nothing() -> None:
        return None

    async def angry_drain() -> None:
        raise RuntimeError("the final write failed")

    async def good_drain() -> None:
        drained.append(1)

    runner = JobRunner()
    runner.add(Job(name="first", interval=60, run=nothing, drain=angry_drain))
    runner.add(Job(name="second", interval=60, run=nothing, drain=good_drain))

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        runner.start()
        await runner.stop()

    assert drained == [1]
    assert "failed its final drain" in caplog.text
