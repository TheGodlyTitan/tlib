"""Replaces a generic class's type parameters with what fills them."""
from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    get_type_hints,
    get_origin,
    get_args,
    TypeVarTuple,
    Annotated,
    Literal,
    TypeVar,
    Unpack,
    Union,
)
from functools import lru_cache
from types import (
    SimpleNamespace, 
    UnionType
)
import sys

from endpoint.errors import DefinitionError

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any


__all__ = (
    "UNRESOLVED",
    "type_arguments",
    "bind_arguments",
    "bind_defaults",
    "fill_parameters",
    "own_parameters",
    "names_parameter",
    "is_alias",
)


UNRESOLVED = (NameError, TypeError, AttributeError, SyntaxError)
"""What evaluating an annotation raises where it cannot be resolved."""


def type_arguments(owner: type, declaring: type) -> dict[Any, Any]:
    """Return what `owner` fills each type parameter of `declaring` with.

    Followed one base at a time, since one variable may stand for
    different parameters in two bases. A parameter nothing fills is
    absent, unless it declares a default. A ``*Ts`` is filled with a tuple
    of types.

    Parameters
    ----------
    owner
        `declaring` or a class derived from it. Its own parameters are never
        filled, so `declaring` itself gives nothing.

    Raises
    ------
    `DefinitionError`
        If a base names a type that is not importable at runtime.
    """
    if owner is declaring:
        return {}

    filled: dict[Any, Any] = {}
    for base in owner.__dict__.get("__orig_bases__", owner.__bases__):
        origin = get_origin(base) or base
        args   = get_args(base)
        # Pydantic makes a class for ``Page[U]``, which `typing` cannot read.
        made = getattr(base, "__pydantic_generic_metadata__", None)
        if isinstance(base, type) and made and made["origin"]:
            origin, args = made["origin"], made["args"]
        if not issubclass(origin, declaring):
            continue
        given = bind_defaults(
            origin, own_parameters(origin), args, owner, origin is not base,
        )
        if origin is not declaring:
            given = {
                parameter: fill_parameters(argument, given)
                for parameter, argument
                in type_arguments(origin, declaring).items()
            }
        filled = {**given, **filled}
    return filled


def bind_arguments(
    parameters: tuple[Any, ...],
    args:       tuple[Any, ...],
    is_named:   bool = False,
) -> dict[Any, Any]:
    """Pair type parameters with arguments, a ``*Ts`` taking several.

    Parameters
    ----------
    is_named
        Whether arguments were written. ``Row[()]`` fills its ``*Ts`` with
        no types, where a bare ``Row`` leaves it open.
    """
    for at, parameter in enumerate(parameters):
        if isinstance(parameter, TypeVarTuple) and (args or is_named):
            stop = len(args) - (len(parameters) - at - 1)
            return {
                **dict(zip(parameters[:at], args)),
                parameter: args[at:stop],
                **dict(zip(parameters[at + 1:], args[stop:])),
            }
    return dict(zip(parameters, args))


def bind_defaults(
    kind:       Any,
    parameters: tuple[Any, ...],
    args:       tuple[Any, ...],
    owner:      type | None = None,
    is_named:   bool        = False,
) -> dict[Any, Any]:
    """Pair the parameters of `kind` with arguments, or else their defaults.

    A default that cannot be read is left out, so only what needs it fails.
    A ``*Ts`` default is left out too, to take any number of items.

    Parameters
    ----------
    kind
        The class or alias declaring `parameters`, where a default written
        as text is read.
    owner
        The class that wrote `args` in a base, where those written as text
        are read. `None` leaves them as they are.
    is_named
        Whether arguments were written, as `bind_arguments` reads it.

    Raises
    ------
    `DefinitionError`
        If an argument names something not importable at runtime.
    """
    given = bind_arguments(parameters, args, is_named)
    # ``Pair[int]`` writes the default of ``B = list[A]`` as it is.
    unfilled = [each for each in parameters if takes_default(each, given)]
    for parameter in unfilled:
        given.pop(parameter, None)
    if owner is not None:
        # What fills a ``*Ts`` is a tuple of them.
        given = {
            name: written_arguments(owner, each) if isinstance(each, tuple)
            else written_arguments(owner, (each,))[0]
            for name, each in given.items()
        }
    unread: set[Any] = set()
    for parameter in unfilled:
        try:
            default = read_default(parameter, kind)
        except DefinitionError:
            unread.add(parameter)
            continue
        # One naming a default that was left out cannot be read either.
        if unread and unread.intersection(
            [default] if isinstance(default, TypeVar)
            else getattr(default, "__parameters__", ()),
        ):
            unread.add(parameter)
            continue
        given[parameter] = fill_parameters(default, given)
    return given


def takes_default(parameter: Any, given: Mapping[Any, Any]) -> bool:
    """Return whether a parameter is given its own default, or nothing."""
    if isinstance(parameter, TypeVarTuple) or not has_default(parameter):
        return False
    if parameter not in given:
        return True
    try:
        return bool(given[parameter] == parameter.__default__)
    except UNRESOLVED:
        return False


# Bounded, since a program may make classes for as long as it runs.
@lru_cache(maxsize=1024)
def read_default(parameter: Any, kind: Any) -> Any:
    """Return a type parameter's default, one written as text resolved.

    Raises
    ------
    `DefinitionError`
        If it names something not importable at runtime.
    """
    try:
        [default] = resolve_names((parameter.__default__,), kind)
    except UNRESOLVED as exc:
        raise DefinitionError(
            f"the default of {parameter.__name__} cannot be resolved at "
            f"runtime: {exc}",
        ) from exc
    return default


def written_arguments(
    owner: type,
    args:  tuple[Any, ...],
) -> tuple[Any, ...]:
    """Return the arguments `owner` wrote in a base, those as text resolved.

    Raises
    ------
    `DefinitionError`
        If one names something not importable at runtime.
    """
    try:
        return resolve_names(args, owner)
    except UNRESOLVED as exc:
        raise DefinitionError(
            f"{owner.__qualname__} names a type that cannot be resolved at "
            f"runtime: {exc}",
        ) from exc


def resolve_names(args: tuple[Any, ...], kind: Any) -> tuple[Any, ...]:
    """Return types with those as text read where `kind` is declared."""
    written = {str(place): given for place, given in enumerate(args)}
    module  = sys.modules.get(kind.__module__)
    local   = {
        each.__name__: each for each in getattr(kind, "__type_params__", ())
    }
    found = get_type_hints(
        SimpleNamespace(__annotations__=written),
        globalns=getattr(module, "__dict__", {}),
        localns=local,
        include_extras=True,
    )
    return tuple(found[place] for place in written)


def fill_parameters(annotation: Any, filled: Mapping[Any, Any]) -> Any:
    """Return `annotation` with each parameter in `filled` replaced.

    One naming no such parameter is returned unchanged, but for a ``type``
    alias that names one of its class, which is opened.
    """
    # What fills a ``*Ts``.
    if isinstance(annotation, tuple):
        return tuple(
            one for item in annotation for one in fill_item(item, filled)
        )
    if isinstance(annotation, TypeVar):
        return filled.get(annotation, annotation)
    if is_alias(annotation):
        return fill_alias(annotation, filled)

    origin = get_origin(annotation)
    if origin is None:
        given = own_parameters(annotation)
        args  = tuple(filled.get(name, name) for name in given)
        return annotation if args == given else annotation[args]
    if origin is Literal:
        return annotation

    given = get_args(annotation)
    if origin is Annotated:
        args = (fill_parameters(given[0], filled), *given[1:])
    else:
        args = fill_parameters(given, filled)
    if args == given:
        return annotation
    # ``*tuple[T, ...]`` has `tuple` as its origin, and `Unpack` takes one
    # type and no tuple of them.
    if getattr(annotation, "__unpacked__", False):
        return Unpack[origin[args]]
    made = args[0] if len(args) == 1 else args
    return (Union if origin is UnionType else origin)[made]


def fill_alias(alias: Any, filled: Mapping[Any, Any]) -> Any:
    """Return what an alias naming its class's parameters stands for, filled.

    ``type Items = list[T]`` in a generic class hides `T` from `typing`. Any
    other alias is returned unchanged.
    """
    if alias in filled:
        return filled[alias]
    if not names_parameter(alias):
        return alias
    # A recursive alias keeps its inner levels as they are: msgspec cannot
    # read one that names a model.
    return fill_parameters(alias.__value__, {**filled, alias: alias})


def names_parameter(
    annotation: Any, seen: frozenset[Any] = frozenset(),
) -> bool:
    """Return whether a type parameter is in `annotation` or its aliases.

    A generic alias named without arguments has only parameters of its own.

    Parameters
    ----------
    seen
        The aliases already being read, which a recursive one names again.
    """
    if isinstance(annotation, (TypeVar, TypeVarTuple)):
        return True
    if is_alias(annotation):
        if annotation in seen or annotation.__type_params__:
            return False
        try:
            value = annotation.__value__
        except UNRESOLVED:
            return False  # `open_alias` reports it.
        return names_parameter(value, seen | {annotation})
    if isinstance(annotation, type) and own_parameters(annotation):
        return True
    return any(names_parameter(each, seen) for each in get_args(annotation))


def is_alias(target: Any) -> bool:
    """Return whether this is a ``type`` alias, without reading it."""
    # By name, since `typing_extensions` has a class of its own.
    return type(target).__name__ == "TypeAliasType"


def fill_item(item: Any, filled: Mapping[Any, Any]) -> tuple[Any, ...]:
    """Return one argument filled, a filled ``*Ts`` giving several."""
    inner = get_args(item)
    if get_origin(item) is Unpack and inner[0] in filled:
        return tuple(filled[inner[0]])
    return (fill_parameters(item, filled),)


def own_parameters(kind: Any) -> tuple[Any, ...]:
    """Return a class's own type parameters, in order.

    Pydantic builds a class for ``Page[T]`` and keeps the `T` still open
    in its metadata, where `typing` does not look.
    """
    if not isinstance(kind, type):
        return ()
    metadata = getattr(kind, "__pydantic_generic_metadata__", None)
    if metadata is not None:
        return tuple(metadata["parameters"])
    return tuple(getattr(kind, "__parameters__", ()))


def has_default(parameter: Any) -> bool:
    """Return whether a type parameter declares one, as Python 3.13 allows."""
    declares = getattr(parameter, "has_default", None)
    return declares is not None and bool(declares())
