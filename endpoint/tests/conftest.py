"""Fixtures more than one of Endpoint's own test modules uses."""
from __future__ import annotations

import pytest

from endpoint.engine import attempts, drivers, exchange, hops, limits
from endpoint.transports import expiry

from library import AWAITED, BLOCKING


@pytest.fixture(params=[BLOCKING, AWAITED], ids=["blocking", "awaited"])
def mode(request):
    """Return each execution mode in turn."""
    return request.param


@pytest.fixture
def clock(monkeypatch):
    """Replace the engine's clock and both its sleeps.

    `waits` lists the seconds slept, and `now` moves only when something
    sleeps or a test sets it.
    """
    class Clock:
        now:   float       = 1000.0
        waits: list[float] = []

        @classmethod
        def monotonic(cls):
            return cls.now

        @classmethod
        def sleep(cls, seconds):
            cls.waits.append(seconds)
            cls.now += seconds

    async def pause(seconds):
        Clock.sleep(seconds)

    for module in (attempts, drivers, exchange, expiry, hops, limits):
        monkeypatch.setattr(module, "time", Clock)
    monkeypatch.setattr(drivers.asyncio, "sleep", pause)
    return Clock
