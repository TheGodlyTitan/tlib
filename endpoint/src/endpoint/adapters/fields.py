from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    get_type_hints,
    get_origin,
    get_args,
    TypeVar,
    Any,
)

from endpoint.errors import DefinitionError

if TYPE_CHECKING:
    from collections.abc import Mapping
    from dataclasses import Field


__all__ = (
    "member_types",
    "open_alias",
    "fill_type",
    "wire_name",
)


def member_types(target: Any, kind: type) -> dict[str, Any]:
    """Return a class's field types, its own type parameters filled in.

    Raises
    ------
    `DefinitionError`
        If an annotation names something not importable at runtime.
    """
    try:
        hints = get_type_hints(kind)
    except NameError as exc:
        raise DefinitionError(
            f"{kind.__qualname__} has a field whose type cannot be resolved "
            f"at runtime: {exc}",
        ) from exc

    filled = dict(zip(getattr(kind, "__parameters__", ()), get_args(target)))
    return {name: fill_type(hint, filled) for name, hint in hints.items()}


def open_alias(target: Any) -> Any:
    """Return what a ``type`` alias stands for, its arguments filled in.

    Anything else is returned unchanged.
    """
    origin = get_origin(target)
    if not hasattr(origin, "__value__"):
        return getattr(target, "__value__", target)
    filled = dict(zip(origin.__type_params__, get_args(target)))
    return fill_type(origin.__value__, filled)


def fill_type(hint: Any, filled: Mapping[Any, Any]) -> Any:
    """Return `hint` with each type parameter replaced by its argument."""
    if isinstance(hint, TypeVar):
        return filled.get(hint, Any)
    parameters = getattr(hint, "__parameters__", ())
    if not parameters or isinstance(hint, type):
        return hint
    return hint[tuple(filled.get(name, Any) for name in parameters)]


def wire_name(spec: Field[Any]) -> str:
    """Return the key one dataclass field is sent and read under."""
    return str(spec.metadata.get("alias", spec.name))
