"""Holds the policy deciding whether and when an attempt is repeated.

A policy only judges an outcome. Whether a request may be repeated at
all, given its method, its idempotency key and its body, is decided by
the engine before a policy is asked.
"""
from .budget import RetryBudget
from .policy import RetryPolicy


__all__ = (
    "RetryBudget",
    "RetryPolicy",
)
