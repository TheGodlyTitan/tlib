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
from inspect import get_annotations
from functools import lru_cache

from endpoint.errors import DefinitionError

from .generics import (
    fill_parameters,
    type_arguments,
    own_parameters,
    bind_defaults,
    read_default,
    has_default,
    names_parameter,
    UNRESOLVED,
    is_alias,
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


ALIAS_LIMIT = 100
"""How many aliases in a row are opened before they must be going round."""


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
    filled = bind_defaults(
        kind, parameters, get_args(target), is_named=target is not kind,
    )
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
                filled = bind_defaults(
                    origin, own_parameters(origin), get_args(base), kind,
                    origin is not base,
                )
                hints.update({
                    name: fill_type(hint, filled)
                    for name, hint in declared_types(origin).items()
                })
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
        If an alias names something not importable at runtime, or leads
        only to other aliases.
    """
    opened = target
    for _ in range(ALIAS_LIMIT):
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
            args   = get_args(target)
            filled = bind_defaults(alias, alias.__type_params__, args)
            value  = fill_type(value, filled)
        target = value
    raise DefinitionError(
        f"type alias {getattr(opened, '__name__', opened)} only leads to "
        f"other aliases, so it names no type",
    )


def fill_type(hint: Any, filled: Mapping[Any, Any]) -> Any:
    """Return `hint` with each type parameter replaced by its argument."""
    if isinstance(hint, TypeVar):
        return argument_for(hint, filled)
    if hides_parameter(hint):
        hint = fill_parameters(hint, filled)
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


def hides_parameter(hint: Any) -> bool:
    """Return whether a ``type`` alias in `hint` names a type parameter."""
    if is_alias(hint):
        return names_parameter(hint)
    return any(hides_parameter(each) for each in get_args(hint))


def argument_for(parameter: Any, filled: Mapping[Any, Any]) -> Any:
    """Return what fills a parameter: its argument, default or `Any`."""
    if parameter in filled:
        return filled[parameter]
    if not has_default(parameter):
        return Any
    return fill_type(read_default(parameter, parameter), filled)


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
