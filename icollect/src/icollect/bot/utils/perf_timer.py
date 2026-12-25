from __future__ import annotations
from contextlib import asynccontextmanager
from typing import AsyncIterator
from time import perf_counter


class PerfTimer:
    """
    Measures elapsed wall-clock time for a block of code.

    Attributes
    ----------
    elapsed_ms : `float`
        Elapsed time in milliseconds, populated after the context
        manager exits. 0.0 until then.
    """

    def __init__(self) -> None:
        self.elapsed_ms: float = 0.0
        self._start: float = 0.0

    def __enter__(self) -> PerfTimer:
        self._start = perf_counter()
        return self

    def __exit__(self, *_exc_info: object) -> None:
        self.elapsed_ms = (perf_counter() - self._start) * 1000


@asynccontextmanager
async def perf_timer() -> AsyncIterator[PerfTimer]:
    """
    Async context manager that times the wrapped block.

    Yields
    ------
    `PerfTimer`
        Timer instance whose `elapsed_ms` is populated once the
        block exits, including if it raises.
    """
    timer = PerfTimer()
    start = perf_counter()
    try:
        yield timer
    finally:
        timer.elapsed_ms = (perf_counter() - start) * 1000