from __future__ import annotations
from typing import Any
from dataclasses import is_dataclass, fields
from datetime import datetime, date, time
from enum import Enum

from .libraries import adapter_advice
from .fields import wire_name
from .structure import PARSED


__all__ = (
    "plain_value",
)


def plain_value(value: Any) -> Any:
    """Return one object the `json` module cannot write as one it can.

    Raises
    ------
    `TypeError`
        If nothing here knows the type, as `json` expects of a hook.
    """
    if is_dataclass(value) and not isinstance(value, type):
        items = ((wire_name(f), getattr(value, f.name)) for f in fields(value))
        return {name: item for name, item in items if item is not None}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    if isinstance(value, (set, frozenset)):
        return list(value)
    if isinstance(value, PARSED):
        return str(value)
    advice = adapter_advice(type(value))
    raise TypeError(
        f"StdlibAdapter cannot write {advice}" if advice is not None
        else f"{type(value).__name__} is not JSON serialisable",
    )
