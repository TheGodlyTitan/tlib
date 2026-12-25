from __future__ import annotations

from .scrydex_exception import ScrydexException


__all__ = (
    "ModelError",
)


class ModelError(ScrydexException):
    """Base for failures to turn a response into a model."""
