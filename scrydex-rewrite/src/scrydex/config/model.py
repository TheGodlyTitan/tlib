"""The base every configuration model is built on."""
from __future__ import annotations
from typing import Any
from datetime import timedelta

from pydantic import (
    field_validator,
    ConfigDict,
)

from scrydex.models import ScrydexModel


__all__ = (
    "ConfigModel",
)


class ConfigModel(ScrydexModel):
    """
    Base for every configuration model component.

    Immutable once built, so a running client cannot have a value
    changed underneath it, and unknown keys are rejected rather than
    dropped. Use `model_copy` to make a changed copy.

    Defaults are validated like anything else, so a default goes through
    the same checks a passed value does.
    """
    model_config = ConfigDict(
        frozen               = True,
        extra                = "forbid",
        validate_default     = True,
        # An error would otherwise quote the input, API key included.
        hide_input_in_errors = True,
    )

    @field_validator(
        "ttl", "endpoint_ttl", "entity_ttl", mode="before", check_fields=False,
    )
    @classmethod
    def _zero_ttl_is_forever(cls, value: Any) -> Any:
        """Convert zero TTLs to the unlimited sentinel before validation."""
        if value == 0 or value == timedelta(0):
            return None
        return value