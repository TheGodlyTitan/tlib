from __future__ import annotations
from typing import TYPE_CHECKING

from pydantic import ValidationError

from scrydex.errors import ModelValidationError

if TYPE_CHECKING:
    from typing import Any
    from pydantic import BaseModel


__all__ = (
    "validate_model",
)


def validate_model[ModelT: BaseModel](model: type[ModelT], data: Any) -> ModelT:
    """Validate a payload and return the resulting model.

    Parameters
    ----------
    data : `Any`
        Original input retained on the exception if validation fails.

    Raises
    ------
    `ModelValidationError`
        If the payload does not fit the model.
    """
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        # A chained traceback would repeat the field errors in the message.
        raise ModelValidationError(model, data, exc) from None
