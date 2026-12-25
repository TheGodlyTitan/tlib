from __future__ import annotations

from .scrydex_exception import ScrydexException


__all__ = (
    "ConfigError",
)


class ConfigError(ScrydexException):
    """A configuration loading failure.

    Invalid model fields raise `pydantic.ValidationError` directly.
    """
