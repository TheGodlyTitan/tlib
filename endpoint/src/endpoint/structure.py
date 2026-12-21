"""Holds the walk that builds standard-library types from plain values.

Follows a declared type and a decoded value together: dataclasses are
constructed, `TypedDict` types and containers have their members built,
enums and dates are read from their wire form. Scalars are returned as
they came, because neither dataclasses nor `TypedDict` check them.
"""
from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    get_type_hints,
    is_typeddict,
    NotRequired,
    get_origin,
    Annotated,
    Required,
    get_args,
    Literal,
    TypeVar,
    Union,
    Any,
)
from dataclasses import is_dataclass, MISSING, fields
from collections.abc import Collection, Mapping
from datetime import datetime, date, time
from types import UnionType, NoneType
from decimal import Decimal
from enum import Enum
from uuid import UUID

from .errors import DefinitionError

if TYPE_CHECKING:
    from dataclasses import Field


__all__ = (
    "OWNING_ADAPTERS",
    "build_dataclass",
    "adapter_advice",
    "expect_mapping",
    "build_mapping",
    "build_scalar",
    "member_types",
    "build_items",
    "build_union",
    "build_value",
    "plain_value",
    "fill_type",
    "wire_name",
    "Mismatch",
    "SCALARS",
    "PARSED",
)


SCALARS = (str, int, float, bool)
"""Types a JSON scalar already is, passed through without a check."""


PARSED = (Decimal, UUID)
"""Types constructed from their text."""


OWNING_ADAPTERS: dict[str, str] = {
    "pydantic": "PydanticAdapter",
    "msgspec":  "MsgspecAdapter",
}
"""The adapter to name for a model from each library not built here."""


class Mismatch(ValueError):
    """A value does not have the shape its declared type needs."""


def build_value(value: Any, target: Any, at: str = "$") -> Any:
    """Return `value` built into `target`.

    Parameters
    ----------
    at
        Where in the document `value` sits, for the error message.

    Raises
    ------
    `Mismatch`
        If the value's structure is not the type's.
    """
    target = getattr(target, "__value__", target)
    origin = get_origin(target)

    if target is None or target is Any or isinstance(target, TypeVar):
        return value
    if origin in (Annotated, Required, NotRequired):
        return build_value(value, get_args(target)[0], at)
    if origin in (Union, UnionType):
        return build_union(value, get_args(target), at)
    if origin is Literal:
        if value in get_args(target):
            return value
        raise Mismatch(f"{at}: {value!r} is not one of {get_args(target)}")
    if target is NoneType:
        if value is None:
            return None
        raise Mismatch(f"{at}: expected null, got {type(value).__name__}")

    kind = origin or target
    if not isinstance(kind, type):
        return value
    if is_dataclass(kind):
        return build_dataclass(value, target, kind, at)
    if is_typeddict(kind):
        members = member_types(target, kind)
        known   = expect_mapping(value, at)
        return {
            key: build_value(item, members.get(key, Any), f"{at}.{key}")
            for key, item in known.items()
        }
    if kind in SCALARS or kind is object:
        return value
    if issubclass(kind, Mapping):
        return build_mapping(value, get_args(target), at)
    if issubclass(kind, Collection) and not issubclass(kind, (str, bytes)):
        return build_items(value, kind, get_args(target), at)
    return build_scalar(value, kind, at)


def build_dataclass(value: Any, target: Any, kind: type, at: str) -> Any:
    """Return a dataclass instance, its fields read by wire name.

    Raises
    ------
    `Mismatch`
        If a field with no default is absent.
    """
    source  = expect_mapping(value, at)
    members = member_types(target, kind)
    built:   dict[str, Any] = {}
    missing: list[str]      = []

    for spec in fields(kind):
        if not spec.init:
            continue
        name = wire_name(spec)
        if name in source:
            member          = members[spec.name]
            built[spec.name] = build_value(source[name], member, f"{at}.{name}")
        elif spec.default is MISSING and spec.default_factory is MISSING:
            missing.append(name)

    if missing:
        listed = ", ".join(missing)
        raise Mismatch(f"{at}: {kind.__name__} is missing {listed}")
    return kind(**built)


def build_union(value: Any, members: tuple[Any, ...], at: str) -> Any:
    """Return `value` as the first member of a union that fits it.

    A scalar has to match its member's class here, unlike elsewhere, or
    ``str | Card`` would accept a mapping as a string.
    """
    if value is None and NoneType in members:
        return None

    reasons: list[str] = []
    for member in members:
        if member in SCALARS:
            accepted = (int, float) if member is float else member
            if isinstance(value, accepted):
                return value
            continue
        if member is NoneType:
            continue
        try:
            return build_value(value, member, at)
        except Mismatch as exc:
            reasons.append(str(exc))

    detail = "; ".join(reasons) or "no structure matched"
    raise Mismatch(
        f"{at}: {type(value).__name__} fits no member of the union ({detail})",
    )


def build_items(
    value:   Any,
    kind:    type,
    members: tuple[Any, ...],
    at:      str,
) -> Any:
    """Return a list, tuple or set with every item built."""
    if not isinstance(value, (list, tuple)):
        raise Mismatch(f"{at}: expected a list, got {type(value).__name__}")

    if kind is tuple and members and members[-1] is not Ellipsis:
        if len(members) != len(value):
            raise Mismatch(
                f"{at}: expected {len(members)} item(s), got {len(value)}",
            )
        return tuple(
            build_value(item, member, f"{at}[{index}]")
            for index, (item, member) in enumerate(zip(value, members))
        )

    member = members[0] if members else Any
    built  = [
        build_value(item, member, f"{at}[{index}]")
        for index, item in enumerate(value)
    ]
    return kind(built) if kind in (tuple, set, frozenset) else built


def build_mapping(value: Any, members: tuple[Any, ...], at: str) -> Any:
    """Return a dictionary with every value built."""
    source = expect_mapping(value, at)
    member = members[1] if len(members) == 2 else Any
    return {
        key: build_value(item, member, f"{at}.{key}")
        for key, item in source.items()
    }


def build_scalar(value: Any, kind: type, at: str) -> Any:
    """Return an enum, date or other parsed scalar from its wire form.

    Raises
    ------
    `DefinitionError`
        If `kind` is a model only another adapter can build.
    `Mismatch`
        If the value is not one `kind` accepts.
    """
    try:
        if issubclass(kind, (date, time)) and isinstance(value, str):
            return kind.fromisoformat(value)
        if issubclass(kind, Enum):
            return kind(value)
        if kind in PARSED:
            return kind(str(value))
    except (ValueError, ArithmeticError) as exc:
        raise Mismatch(f"{at}: {exc}") from exc

    if isinstance(value, kind):
        return value
    advice = adapter_advice(kind)
    if advice is not None:
        raise DefinitionError(f"StdlibAdapter cannot build {advice}")
    raise Mismatch(f"{at}: cannot build {kind.__name__} from {value!r}")


def adapter_advice(kind: type) -> str | None:
    """Return which adapter a foreign model needs, or `None` if not one."""
    for base in kind.__mro__:
        owner = OWNING_ADAPTERS.get(base.__module__.partition(".")[0])
        if owner is not None:
            return (
                f"{kind.__name__}; set ADAPTER = {owner} on the client, or "
                f"AdapterRegistry to mix model libraries"
            )
    return None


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


def fill_type(hint: Any, filled: Mapping[Any, Any]) -> Any:
    """Return `hint` with each type parameter replaced by its argument."""
    if isinstance(hint, TypeVar):
        return filled.get(hint, Any)
    parameters = getattr(hint, "__parameters__", ())
    if not parameters or isinstance(hint, type):
        return hint
    return hint[tuple(filled.get(name, Any) for name in parameters)]


def expect_mapping(value: Any, at: str) -> Mapping[str, Any]:
    """Return `value` if it is an object, or raise `Mismatch`."""
    if isinstance(value, Mapping):
        return value
    raise Mismatch(f"{at}: expected an object, got {type(value).__name__}")


def wire_name(spec: Field[Any]) -> str:
    """Return the key one dataclass field is sent and read under."""
    return str(spec.metadata.get("alias", spec.name))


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
