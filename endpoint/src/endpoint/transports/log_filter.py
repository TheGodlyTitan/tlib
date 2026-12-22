"""Keeps queries and passwords out of HTTPX's own request log."""
from __future__ import annotations
from typing import TYPE_CHECKING
from contextlib import contextmanager
from contextvars import ContextVar
import logging

if TYPE_CHECKING:
    from collections.abc import Iterator


__all__ = (
    "hide_queries",
    "URLFilter",
    "watch_log",
    "SENDING",
    "FILTER",
)


SENDING: ContextVar[bool] = ContextVar("endpoint_sending", default=False)
"""Whether the current thread or task is sending for a transport."""


class URLFilter(logging.Filter):
    """Removes the query and user information from each URL logged.

    Only records made inside `hide_queries` change, so an application's
    own use of HTTPX logs as it did.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        """Return True, having rewritten the URLs among the arguments."""
        if SENDING.get() and isinstance(record.args, tuple):
            import httpx2

            record.args = tuple(
                arg.copy_with(query=None, userinfo=b"")
                if isinstance(arg, httpx2.URL) else arg
                for arg in record.args
            )
        return True


FILTER = URLFilter()
"""The one instance, which a logger accepts once however often it is added."""


def watch_log() -> None:
    """Add the filter to HTTPX's logger."""
    logging.getLogger("httpx2").addFilter(FILTER)


@contextmanager
def hide_queries() -> Iterator[None]:
    """Hide the query of every URL HTTPX logs inside the block."""
    token = SENDING.set(True)
    try:
        yield
    finally:
        SENDING.reset(token)
