"""Keeps queries, fragments and passwords out of HTTPX's own request log."""
from __future__ import annotations
from typing import TYPE_CHECKING
from contextlib import contextmanager
from contextvars import ContextVar
import logging

from endpoint.messages import LATE_PASSWORD

if TYPE_CHECKING:
    from collections.abc import Iterator
    import httpx2
    from endpoint.messages import Request


__all__ = (
    "hide_queries",
    "URLFilter",
    "shown_url",
    "watch_log",
    "SENDING",
    "FILTER",
)


SENDING: ContextVar[str | None] = ContextVar("endpoint_sending", default=None)
"""The URL the current thread or task is sending to for a transport."""


class URLFilter(logging.Filter):
    """Removes the query, fragment and user information from each URL logged.

    Only the scheme is left of one whose path may hold a password. Only
    records made inside `hide_queries` change, so an application's own use
    of HTTPX logs as it did.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        """Return True, having rewritten the URLs among the arguments."""
        asked = SENDING.get()
        if asked is not None and isinstance(record.args, tuple):
            import httpx2

            record.args = tuple(
                shown_url(arg, asked) if isinstance(arg, httpx2.URL) else arg
                for arg in record.args
            )
        return True


def shown_url(url: httpx2.URL, asked: str) -> httpx2.URL | str:
    """Return a URL as HTTPX's log may show it.

    Parameters
    ----------
    asked
        The URL as the request gave it. HTTPX drops an empty or default port,
        without which a password after it reads as an ordinary path.
    """
    if LATE_PASSWORD.match(asked) or LATE_PASSWORD.match(str(url)):
        return f"{url.scheme}://..."
    return url.copy_with(query=None, fragment=None, userinfo=b"")


FILTER = URLFilter()
"""The one instance, which a logger accepts once however often it is added."""


def watch_log() -> None:
    """Add the filter to HTTPX's logger."""
    logging.getLogger("httpx2").addFilter(FILTER)


@contextmanager
def hide_queries(request: Request) -> Iterator[None]:
    """Hide each logged URL's query, fragment and password inside the block."""
    token = SENDING.set(request.url)
    try:
        yield
    finally:
        SENDING.reset(token)
