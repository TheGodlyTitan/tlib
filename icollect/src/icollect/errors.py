from __future__ import annotations


__all__ = (
    "iCollectException",
    "ConfigError",
    "MissingEnvironmentVariable",
)


# ── Roots ─────────────────────────────────────────────────────────────────────
#
# A top-level module rather than a package member, because the error
# modules of `bot`, `cache`, `database`, `pools` and `content` all root
# themselves here and nothing may import a stratum to reach a base.
# This module imports nothing.

class iCollectException(Exception):
    """
    Base class for every error raised by this application.

    Catching this (rather than bare Exception) distinguishes an
    anticipated, application-level failure from a genuine bug or an
    unrelated library exception.
    """

# ── Config ────────────────────────────────────────────────────────────────────
#
# Here rather than in `icollect/config/` for one reason: importing any
# submodule of a package runs that package's `__init__.py` first, and
# `icollect/config/__init__.py` composes every component's config
# section. `pools/errors.py` raising a `ConfigError` from
# `icollect.config.errors` would therefore be pools -> config -> pools.
# Beside the base they subclass costs nothing and cannot cycle.

class ConfigError(iCollectException):
    """
    Base class for all configuration-loading and validation errors.
    """


class MissingEnvironmentVariable(ConfigError):
    """
    Raised when a required environment variable is not set.

    Attributes
    ----------
    variable : `str`
        The name of the missing environment variable.
    """

    def __init__(self, variable: str) -> None:
        self.variable = variable
        super().__init__(f"Required environment variable not set: {variable}")
