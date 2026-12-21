from __future__ import annotations


__all__ = (
    "Mismatch",
)


class Mismatch(ValueError):
    """A value does not have the shape its declared type needs."""
