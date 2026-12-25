from __future__ import annotations
from typing import TYPE_CHECKING

from .model_error import ModelError

if TYPE_CHECKING:
    from typing import Any
    from pydantic import (
        ValidationError,
        BaseModel,
    )


__all__ = (
    "ModelValidationError",
)


class ModelValidationError(ModelError):
    """A payload that failed model validation.

    Unknown values of `scrydex.lib.ScrydexEnum` remain raw values.

    Attributes
    ----------
    model : `type[BaseModel]`
        Model class that rejected the payload.
    raw_data : `Any`
        Original input before validation.
    validation_error : `ValidationError`
        Original Pydantic exception with full field details.
    """

    def __init__(
        self,
        model:            type[BaseModel],
        raw_data:         Any,
        validation_error: ValidationError,
    ) -> None:
        self.model            = model
        self.raw_data         = raw_data
        self.validation_error = validation_error

        record = (
            f" {raw_data["id"]}"
            if isinstance(raw_data, dict) and "id" in raw_data
            else ""
        )
        detail = "\n".join(
            f"  {".".join(str(part) for part in error["loc"])}: "
            f"{error["msg"]} (got {clip(error["input"])})"
            for error in validation_error.errors(include_url=False)
        )

        super().__init__(
            f"{model.__name__}{record} could not validate the response "
            f"({validation_error.error_count()} error(s)):\n{detail}",
        )


def clip(value: Any, limit: int = 120) -> str:
    """Return the input's repr with an ellipsis if truncated.

    Parameters
    ----------
    limit : `int`
        Number of characters to keep before the ellipsis.
    """
    text = repr(value)
    return text if len(text) <= limit else f"{text[:limit]}..."
