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
    TypeVarTuple,
    ForwardRef,
    Annotated,
    get_args,
    Literal,
    TypeVar,
    Unpack,
)
import sys

from endpoint.errors import DefinitionError
from endpoint.adapters import (
    fill_parameters,
    type_arguments,
    bind_arguments,
    own_parameters,
    bind_defaults,
)

from .hints import (
    NamedAnnotation,
    UNRESOLVED,
)

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "open_parameters",
    "type_argument",
)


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
        msgspec struct and a dataclass with ``slots=True`` cannot, nor any
        dataclass that `PydanticAdapter` or `MsgspecAdapter` built. Give each
        target a subclass: ``class SpeciesLink(Reference[Species])``.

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

    parameters = own_parameters(origin)
    given      = bind_arguments(parameters, args)
    # Without arguments they were lost, and a default would be a guess.
    if args:
        given |= bind_defaults(origin, parameters, args)
    found = type_arguments(origin, generic).get(parameter, parameter)
    found = fill_parameters(found, given)
    if isinstance(parameter, TypeVarTuple):
        if found is parameter:
            found = given.get(parameter, parameter)
        # One type is the argument. Several, or none, are no type to build.
        if isinstance(found, tuple):
            found = found[0] if len(found) == 1 else parameter
        if (
            found is parameter
            or get_origin(found) is Unpack
            or getattr(found, "__unpacked__", False)
        ):
            raise unfilled(kind, generic, parameter)
    # Pydantic keeps ``Page["Card"]`` as the text itself.
    if names_text(found):
        scope = vars(sys.modules[kind.__module__])
        try:
            hints = get_type_hints(
                NamedAnnotation(found),
                globalns       = scope,
                include_extras = True,
            )
        except UNRESOLVED as exc:
            raise DefinitionError(
                f"{kind.__name__} names a type that cannot be resolved at "
                f"runtime: {exc}",
            ) from exc
        found = hints["annotation"]

    # A mount may leave a ``*Ts`` open, so `open_parameters` counts none.
    if open_parameters(found, ()) or (get_origin(found) is not None and any(
        isinstance(each, TypeVarTuple)
        for each in getattr(found, "__parameters__", ())
    )):
        raise unfilled(kind, generic, parameter)
    return found


def names_text(annotation: Any) -> bool:
    """Return whether an annotation names a type as text, at any depth.

    A `Literal` and what `Annotated` adds may hold text that names none.
    """
    if isinstance(annotation, ForwardRef | str):
        return True
    origin = get_origin(annotation)
    if origin is Literal:
        return False
    given = get_args(annotation)
    return any(map(names_text, given[:1] if origin is Annotated else given))


def unfilled(kind: type, generic: type, parameter: Any) -> DefinitionError:
    """Return the error for a value not saying what fills `parameter`."""
    return DefinitionError(
        f"this {kind.__name__} does not say what fills "
        f"{generic.__name__}[{parameter}]; name it on the field, or in a "
        f"subclass for a msgspec struct or a dataclass with slots=True",
    )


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
