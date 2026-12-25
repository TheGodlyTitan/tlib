from __future__ import annotations
import logging


__all__ = (
    "PlainFormatter",
)


class PlainFormatter(logging.Formatter):
    """Log formatter for output that takes no colour."""

    def __init__(self) -> None:
        super().__init__(
            fmt     = "%(asctime)s %(levelname)-8s %(name)s %(message)s",
            datefmt = "%Y-%m-%d %H:%M:%S",
        )
