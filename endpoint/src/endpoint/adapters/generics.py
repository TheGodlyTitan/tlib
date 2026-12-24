"""Replaces a generic class's type parameters with what fills them."""
from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    get_type_hints,
    get_origin,
    TypeVarTuple,
    Annotated,
    get_args,
    Literal,
    TypeVar,
    Unpack,
    Union,
)
from types import SimpleNamespace, UnionType
import sys

from endpoint.errors import DefinitionError

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any


__all__ = (
    "type_arguments",
    "bind_arguments",
    "fill_parameters",
    "own_parameters",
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
        `declaring` or a class derived from it.

    Raises
    ------
    `DefinitionError`
        If a base names a type that is not importable at runtime.
    """
    if owner is declaring:
        return with_defaults(declaring, {})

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
        args  = written_arguments(owner, args)
        given = with_defaults(
            origin, bind_arguments(own_parameters(origin), args),
        )
        if origin is not declaring:
            given = {
                parameter: fill_parameters(argument, given)
                for parameter, argument
                in type_arguments(origin, declaring).items()
            }
        filled = {**given, **filled}
    return filled


def with_defaults(kind: type, given: dict[Any, Any]) -> dict[Any, Any]:
    """Add to `given` the default of each parameter of `kind` it leaves."""
    for parameter in own_parameters(kind):
        # A ``*Ts`` default is left open, to take any number of items.
        if isinstance(parameter, TypeVarTuple) or not has_default(parameter):
            continue
        try:
            [default] = written_arguments(kind, (parameter.__default__,))
        except (*UNRESOLVED, DefinitionError):
            # Only a type checker can read it. Left out, so whatever needs
            # it finds the parameter unfilled.
            continue
        # ``Pair[int]`` writes the default of ``B = list[A]`` as it is.
        if given.setdefault(parameter, default) == default:
            given[parameter] = fill_parameters(default, given)
    return given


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
    written = {str(place): given for place, given in enumerate(args)}
    module  = sys.modules.get(owner.__module__)
    local   = {
        each.__name__: each for each in getattr(owner, "__type_params__", ())
    }
    try:
        found = get_type_hints(
            SimpleNamespace(__annotations__=written),
            globalns=getattr(module, "__dict__", {}),
            localns=local,
            include_extras=True,
        )
    except UNRESOLVED as exc:
        raise DefinitionError(
            f"{owner.__qualname__} names a type that cannot be resolved at "
            f"runtime: {exc}",
        ) from exc
    return tuple(found[place] for place in written)


def fill_parameters(annotation: Any, filled: Mapping[Any, Any]) -> Any:
    """Return `annotation` with each parameter in `filled` replaced.

    One naming no such parameter is returned unchanged.
    """
    # What fills a ``*Ts``.
    if isinstance(annotation, tuple):
        return tuple(
            one for item in annotation for one in fill_item(item, filled)
        )
    if isinstance(annotation, TypeVar):
        return filled.get(annotation, annotation)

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
    return (Union if origin is UnionType else origin)[args]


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
