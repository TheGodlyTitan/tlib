"""Reads a Congress.gov collection across its pages.

The API hands back the next page as a complete URL in
``pagination.next``, query string and every filter included. Following
that link beats rebuilding the request with a bumped offset: the link
already carries whatever the original call filtered on, so nothing can
drift between pages.

Endpoint walks. What is left here is this API's one decision, where the
next link lives.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any

    from .models import Page


__all__ = (
    "next_link",
)


def next_link(page: Page[Any], sent: Mapping[str, Any]) -> str | None:
    """Return the URL of the page after this one, or `None` on the last."""
    return page.pagination.next
