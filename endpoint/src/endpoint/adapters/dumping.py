from __future__ import annotations

from dataclasses import fields, is_dataclass
from datetime import date, time
from enum import Enum
from typing import Any

from .fields import wire_name
from .libraries import adapter_advice
from .structure import PARSED


__all__ = (
    "plain_value",
)


TEMPORAL = (date, time)
"""Types written in ISO 8601 form; `date` also covers `datetime`."""

SETS = (set, frozenset)
"""Types written as a JSON array, in no guaranteed order."""


def plain_value(value: Any) -> Any:
    """Return one object the `json` module cannot write as one it can.

    Dataclass fields set to `None` are left out.

    Raises
    ------
    `TypeError`
        If nothing here knows the type, as `json` expects of a hook.
    """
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
        raise TypeError(f"StdlibAdapter cannot write {advice}")
    raise TypeError(f"{kind.__name__} is not JSON serialisable")