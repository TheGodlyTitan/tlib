from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    get_type_hints,
    is_typeddict,
    get_origin,
    get_args,
    TypeVarTuple,
    TypeVar,
    NewType,
    Unpack,
    Any,
)
from functools import lru_cache
from inspect import get_annotations

from endpoint.errors import DefinitionError

from .generics import (
    written_arguments,
    fill_parameters,
    type_arguments,
    has_default,
    UNRESOLVED,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from dataclasses import Field


__all__ = (
    "declared_types",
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
    parameters = getattr(kind, "__parameters__", ())
    if not parameters and not getattr(kind, "__orig_bases__", None):
        return dict(declared_types(kind))
    filled = bind_arguments(parameters, get_args(target))
    return {
        name: fill_type(hint, filled)
        for name, hint in declared_types(kind).items()
    }


# Bounded, since a program may make classes for as long as it runs.
@lru_cache(maxsize=1024)
def declared_types(kind: type) -> Mapping[str, Any]:
    """Return a class's field types, in terms of its own type parameters.

    A field a generic base declares has that base's parameters replaced by
    what `kind` fills them with.

    Raises
    ------
    `DefinitionError`
        If an annotation names something not importable at runtime.
    """
    try:
        # A TypedDict's MRO leaves out its bases, whose parameters it names.
        known = inherited_parameters(kind) if is_typeddict(kind) else None
        hints = get_type_hints(kind, localns=known)
    except UNRESOLVED as exc:
        raise DefinitionError(
            f"{kind.__qualname__} has a field whose type cannot be resolved "
            f"at runtime: {exc}",
        ) from exc

    # A TypedDict copies its bases' fields, and keeps no trace of them in its
    # MRO.
    if is_typeddict(kind):
        for base in reversed(getattr(kind, "__orig_bases__", ())):
            origin: Any = get_origin(base) or base
            if is_typeddict(origin):
                args = written_arguments(kind, get_args(base))
                hints.update(
                    member_types(origin[args] if args else origin, origin),
                )
        return hints

    for name, hint in hints.items():
        declaring = next(
            klass for klass in kind.__mro__ if name in get_annotations(klass)
        )
        hints[name] = fill_parameters(hint, type_arguments(kind, declaring))
    return hints


def open_alias(target: Any) -> Any:
    """Return what a ``type`` alias or a `NewType` stands for.

    A generic alias has its arguments filled in, and an alias of an alias
    is opened too. Anything else is returned unchanged.

    Raises
    ------
    `DefinitionError`
        If an alias names something not importable at runtime.
    """
    while True:
        if isinstance(target, NewType):
            target = target.__supertype__
            continue
        origin = get_origin(target)
        alias: Any = origin if is_alias(origin) else target
        if not is_alias(alias):
            return target
        try:
            value = alias.__value__
        except UNRESOLVED as exc:
            raise DefinitionError(
                f"type alias {alias.__name__} cannot be resolved at "
                f"runtime: {exc}",
            ) from exc
        if alias.__type_params__:
            filled = bind_arguments(alias.__type_params__, get_args(target))
            value  = fill_type(value, filled)
        target = value


def is_alias(target: Any) -> bool:
    """Return whether this is a ``type`` alias, without reading it."""
    # By name, since `typing_extensions` has a class of its own.
    return type(target).__name__ == "TypeAliasType"


def fill_type(hint: Any, filled: Mapping[Any, Any]) -> Any:
    """Return `hint` with each type parameter replaced by its argument."""
    if isinstance(hint, TypeVar):
        return argument_for(hint, filled)
    parameters = getattr(hint, "__parameters__", ())
    if not parameters or isinstance(hint, type):
        return hint
    given: list[Any] = []
    for name in parameters:
        if isinstance(name, TypeVarTuple):
            # Nothing for `Ts` means any number of items: ``tuple[Any]`` would
            # be one, and the rest of the hint has to stand.
            given.extend(filled.get(name, (Unpack[tuple[Any, ...]],)))
        else:
            given.append(argument_for(name, filled))
    return hint[tuple(given)]


def argument_for(parameter: Any, filled: Mapping[Any, Any]) -> Any:
    """Return what fills a parameter: its argument, default or `Any`."""
    if parameter in filled:
        return filled[parameter]
    if has_default(parameter):
        return fill_type(parameter.__default__, filled)
    return Any


def bind_arguments(
    parameters: tuple[Any, ...],
    args:       tuple[Any, ...],
) -> dict[Any, Any]:
    """Pair type parameters with arguments, a ``*Ts`` taking several."""
    for at, parameter in enumerate(parameters):
        if isinstance(parameter, TypeVarTuple) and args:
            stop = len(args) - (len(parameters) - at - 1)
            return {
                **dict(zip(parameters[:at], args)),
                parameter: args[at:stop],
                **dict(zip(parameters[at + 1:], args[stop:])),
            }
    return dict(zip(parameters, args))


def wire_name(spec: Field[Any]) -> str:
    """Return the key one dataclass field is sent and read under."""
    return str(spec.metadata.get("alias", spec.name))


def inherited_parameters(kind: Any) -> dict[str, Any]:
    """Return the type parameters of a class and all its bases, by name."""
    found: dict[str, Any] = {}
    for base in getattr(kind, "__orig_bases__", ()):
        found.update(inherited_parameters(get_origin(base) or base))
    for parameter in getattr(kind, "__type_params__", ()):
        found[parameter.__name__] = parameter
    return found
