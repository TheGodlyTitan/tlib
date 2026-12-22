"""Holds the reader for the rate-limit headers most APIs report.

``X-RateLimit-Limit``, ``X-RateLimit-Remaining`` and
``X-RateLimit-Reset`` are a convention rather than a standard, so any of
them may be absent and each reads as unknown when it is.
"""
from .reading import (
    integer_header,
    RateLimit,
)
from .reset import RateLimitReset
from .tracker import RateLimitTracker


__all__ = (
    "RateLimitTracker",
    "RateLimitReset",
    "integer_header",
    "RateLimit",
)
