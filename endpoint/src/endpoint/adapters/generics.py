"""Replaces a generic class's type parameters with what fills them."""
from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    get_origin,
    Annotated,
    get_args,
    Literal,
    TypeVar,
    Union,
)
from types import UnionType

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any


__all__ = (
    "type_arguments",
    "fill_parameters",
    "own_parameters",
)


def type_arguments(owner: type, declaring: type) -> dict[Any, Any]:
    """Return what `owner` fills each type parameter of `declaring` with.

    Followed one base at a time, since one variable may stand for
    different parameters in two bases. A parameter nothing fills is
    absent, unless it declares a default.

    Parameters
    ----------
    owner
        `declaring` or a class derived from it.
    """
    if owner is declaring:
        return {}

    filled: dict[Any, Any] = {}
    for base in owner.__dict__.get("__orig_bases__", owner.__bases__):
        origin = get_origin(base) or base
        if not issubclass(origin, declaring):
            continue
        given = dict(zip(own_parameters(origin), get_args(base)))
        for parameter in own_parameters(origin):
            if parameter not in given and has_default(parameter):
                given[parameter] = parameter.__default__
        if origin is not declaring:
            given = {
                parameter: fill_parameters(argument, given)
                for parameter, argument
                in type_arguments(origin, declaring).items()
            }
        filled = {**given, **filled}
    return filled


def fill_parameters(annotation: Any, filled: Mapping[Any, Any]) -> Any:
    """Return `annotation` with each parameter in `filled` replaced.

    One naming no such parameter is returned unchanged.
    """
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
        args = tuple(fill_parameters(item, filled) for item in given)
    if args == given:
        return annotation
    return (Union if origin is UnionType else origin)[args]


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
