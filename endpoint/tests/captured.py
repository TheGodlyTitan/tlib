"""Serves the response bodies captured for the examples."""
from __future__ import annotations
from pathlib import Path

from endpoint.testing import Route


__all__ = (
    "EXAMPLES",
    "answer",
)


EXAMPLES = Path(__file__).parents[1] / "examples"


def answer(
    path: str, fixture: str, media: str, status: int = 200,
) -> Route:
    """Return a route serving one captured fixture under its media type."""
    api, name = fixture.split("/")
    content   = (EXAMPLES / api / "tests" / "fixtures" / name).read_bytes()
    return Route("GET", path, status, content, {"content-type": media})
