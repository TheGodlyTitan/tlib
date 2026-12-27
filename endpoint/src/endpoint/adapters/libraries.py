from __future__ import annotations
from typing import (
    get_origin, 
    get_args, 
    Any
)
from dataclasses import is_dataclass
from importlib import import_module

from endpoint.errors import ConfigurationError

from .fields import open_alias


__all__ = (
    "MODEL_LIBRARIES",
    "OWNING_ADAPTERS",
    "model_libraries",
    "value_libraries",
    "require_library",
    "adapter_advice",
    "is_pydantic_dataclass",
)


OWNING_ADAPTERS: dict[str, str] = {
    "pydantic": "PydanticAdapter",
    "msgspec":  "MsgspecAdapter",
}
"""The adapter to name for a model from each library not built here."""

MODEL_LIBRARIES: frozenset[str] = frozenset(OWNING_ADAPTERS)
"""Packages whose types only their own adapter can build."""

PLAIN_LEAF_IDS: frozenset[int] = frozenset(
    map(id, (str, int, float, bool, type(None))),
)
"""Ids of the classes most of a body is made of, none from a model library.

Ids, so that no metaclass is asked to hash or compare a body's class.
"""


def require_library(name: str) -> None:
    """Raise if an adapter's model library cannot be imported.

    Raises
    ------
    `ConfigurationError`
        If it is not installed, naming the extra that installs it.
    """
    try:
        import_module(name)
    except ImportError as exc:
        raise ConfigurationError(
            f"{OWNING_ADAPTERS[name]} needs {name}, which is not installed; "
            f"install endpoint[{name}]",
        ) from exc


def adapter_advice(kind: type) -> str | None:
    """Return which adapter a foreign model needs, or `None` if not one."""
    for base in kind.__mro__:
        owner = OWNING_ADAPTERS.get(base.__module__.partition(".")[0])
        if owner is not None:
            return (
                f"{kind.__name__}; set ADAPTER = {owner} on the client, or "
                f"AdapterRegistry to mix model libraries, which does not look "
                f"inside a dataclass"
            )
    return None


def is_pydantic_dataclass(kind: type) -> bool:
    """Return whether Pydantic made this dataclass, and so knows its aliases.

    A stdlib subclass of one is not: the validator it inherits lacks its own
    fields.
    """
    return is_dataclass(kind) and "__pydantic_validator__" in vars(kind)


def model_libraries(target: Any, opened: tuple[Any, ...] = ()) -> frozenset[str]:
    """Return which of `MODEL_LIBRARIES` a type is built from.

    Reads class ancestry and type arguments, so it imports nothing.

    Parameters
    ----------
    opened
        The ``type`` aliases already being read, so one that names itself
        does not recurse.
    """
    if target in opened:
        return frozenset()
    alias  = target
    target = open_alias(alias)
    if target is not alias:
        opened = (*opened, alias)
    found  = {
        base.__module__.partition(".")[0]
        for base in getattr(target, "__mro__", ())
    }
    # A Pydantic dataclass has no base from `pydantic`. `PD[int]` is no class.
    kind = get_origin(target) or target
    if isinstance(kind, type) and "__pydantic_validator__" in vars(kind):
        found.add("pydantic")
    nested = [model_libraries(each, opened) for each in get_args(target)]
    return MODEL_LIBRARIES.intersection(found).union(*nested)


def value_libraries(value: Any) -> frozenset[str]:
    """Return which of `MODEL_LIBRARIES` a value's own models come from."""
    found: set[str]       = set()
    # Each container and class, held here so that no id is reused.
    seen:  dict[int, Any] = {}
    pending = [value]
    while pending:
        item = pending.pop()
        if not isinstance(item, (dict, list, tuple, set, frozenset)):
            kind = type(item)
            if id(kind) not in PLAIN_LEAF_IDS and id(kind) not in seen:
                seen[id(kind)] = kind
                found |= model_libraries(kind)
        elif id(item) not in seen:
            seen[id(item)] = item
            pending += item.values() if isinstance(item, dict) else item
    return frozenset(found)
