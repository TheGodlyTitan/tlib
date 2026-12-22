"""Replaces a generic component's type parameters with what fills them.

``class Cards(Records[Card])`` says that `T` in `Records` is `Card`. A
return annotation of ``list[T]`` declared on `Records` is ``list[Card]``
for `Cards`, and is what a type checker promises its caller.
"""
from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    get_type_hints,
    get_origin,
    ForwardRef,
    Annotated,
    get_args,
    Literal,
    TypeVar,
    Union,
)
from types import UnionType
import sys

from endpoint.errors import DefinitionError

from .hints import NamedAnnotation

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any


__all__ = (
    "type_arguments",
    "fill_parameters",
    "open_parameters",
    "own_parameters",
    "type_argument",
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


def type_argument(value: object, generic: type) -> Any:
    """Return what fills the type parameter of `generic` for one value.

    A field declared ``Reference[Species]`` decodes to a value this gives
    `Species` for, so an SDK can follow a link without being told what it
    leads to.

    Parameters
    ----------
    value
        An instance of `generic` or of a class derived from it.
    generic
        A class with one type parameter.

    Raises
    ------
    `DefinitionError`
        If nothing fills the parameter, or the value did not keep it. A
        msgspec struct and a dataclass with ``slots=True`` cannot, so give
        each target a subclass: ``class SpeciesLink(Reference[Species])``.

    Examples
    --------
    .. code-block:: python

        def resolve[T](self, reference: Reference[T]) -> T:
            model = type_argument(reference, Reference)
            return self.follow(reference.url, model)
    """
    kind = type(value)
    if not isinstance(value, generic) or len(own_parameters(generic)) != 1:
        raise DefinitionError(
            f"type_argument needs an instance of a class with one type "
            f"parameter; got a {kind.__name__} and {generic.__name__}",
        )

    [parameter]  = own_parameters(generic)
    origin, args = named_arguments(value, generic)

    given = dict(zip(own_parameters(origin), args))
    found = type_arguments(origin, generic).get(parameter, parameter)
    found = fill_parameters(found, given)
    if isinstance(found, ForwardRef):
        scope = vars(sys.modules[kind.__module__])
        try:
            hints = get_type_hints(NamedAnnotation(found), globalns=scope)
        except NameError as exc:
            raise DefinitionError(
                f"{kind.__name__} names a type that cannot be resolved at "
                f"runtime: {exc}",
            ) from exc
        found = hints["annotation"]

    if open_parameters(found, ()):
        raise DefinitionError(
            f"this {kind.__name__} does not say what fills "
            f"{generic.__name__}[{parameter}]; name it on the field, or in a "
            f"subclass for a msgspec struct or a dataclass with slots=True",
        )
    return found


def named_arguments(
    value: object, generic: type,
) -> tuple[type, tuple[Any, ...]]:
    """Return the generic class a value was made from, and its arguments.

    Python records them on the instance, and Pydantic on a class it makes
    for them. Where neither did, they are the value's class and nothing.
    """
    alias  = getattr(value, "__orig_class__", None)
    origin = get_origin(alias)
    if isinstance(origin, type):
        return origin, get_args(alias)

    for klass in type(value).__mro__:
        metadata = getattr(klass, "__pydantic_generic_metadata__", None)
        if metadata and metadata["args"] and issubclass(klass, generic):
            return metadata["origin"], metadata["args"]
    return type(value), ()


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


def open_parameters(annotation: Any, declared: tuple[Any, ...]) -> list[str]:
    """Return the names of the type parameters an annotation still holds.

    A generic model named without arguments has parameters of its own,
    which are not counted. One in `declared` always is.
    """
    if isinstance(annotation, TypeVar):
        return [annotation.__name__]
    origin = get_origin(annotation)
    if origin is None:
        return [
            name.__name__ for name in own_parameters(annotation)
            if name in declared
        ]
    if origin is Literal:
        return []
    given  = get_args(annotation)
    nested = given[:1] if origin is Annotated else given
    return [
        name for item in nested for name in open_parameters(item, declared)
    ]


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
