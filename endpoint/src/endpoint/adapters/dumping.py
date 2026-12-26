from __future__ import annotations
from dataclasses import (
    is_dataclass,
    fields, 
)
from typing import Any
from enum import Enum
import datetime as dt

from .fields import wire_name
from .libraries import adapter_advice
from .structure import PARSED, REFUSALS


__all__ = (
    "plain_value",
)


TEMPORAL = (dt.date, dt.time)
"""Types written in ISO 8601 form; `date` also covers `datetime`."""

SETS = (set, frozenset)
"""Types written as a JSON array, in no guaranteed order."""


def plain_value(value: Any) -> Any:
    """Return one object the `json` module cannot write as one it can.

    Dataclass fields set to `None` are left out. Pydantic writes a dataclass
    of its own, and all it holds, since only it knows the aliases.

    Raises
    ------
    `TypeError`
        If nothing here knows the type, as `json` expects of a hook, or a
        Pydantic dataclass's own code fails.
    """
    # `vars`, as an inherited serializer lacks a stdlib subclass's own fields.
    serializer = vars(type(value)).get("__pydantic_serializer__")
    if serializer is not None and is_dataclass(value):
        try:
            return serializer.to_python(
                value, mode="json", by_alias=True, exclude_none=True,
            )
        except (RuntimeError, NameError, SyntaxError, *REFUSALS) as exc:
            raise TypeError(str(exc)) from exc
    if is_dataclass(value) and not isinstance(value, type):
        return {
            wire_name(field): item
            for field in fields(value)
            if (item := getattr(value, field.name)) is not None
        }
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, TEMPORAL):
        return value.isoformat()
    if isinstance(value, SETS):
        return list(value)
    if isinstance(value, PARSED):
        return str(value)

    kind = type(value)
    if (advice := adapter_advice(kind)) is not None:
        raise TypeError(f"this adapter cannot write {advice}")
    raise TypeError(f"{kind.__name__} is not JSON serialisable")