from __future__ import annotations
from typing import TYPE_CHECKING, get_type_hints, get_origin, Annotated, get_args
from contextlib import suppress
from inspect import signature, unwrap
import builtins
import sys

from endpoint.errors import DefinitionError

if sys.version_info >= (3, 14):
    from annotationlib import Format, get_annotations

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from inspect import Parameter
    from typing import Any


__all__ = (
    "written_annotations",
    "declared_arguments",
    "NamedAnnotation",
    "UNRESOLVED",
    "type_hints",
)


UNRESOLVED = (NameError, TypeError, AttributeError, SyntaxError)
"""What evaluating an annotation raises where it cannot be resolved."""


def type_hints(
    fn:    Callable[..., Any],
    owner: type | None = None,
) -> Mapping[str, Any]:
    """Return `fn`'s annotations with `Annotated` metadata preserved.

    A return annotation that cannot be resolved is left out, since an
    operation naming its `response=` never reads it.

    Parameters
    ----------
    owner
        The class declaring `fn`. Its type parameters are in scope for an
        annotation, and `get_type_hints` alone does not see them.

    Raises
    ------
    `DefinitionError`
        If a parameter's annotation cannot be resolved, which usually
        means it names something imported only under ``TYPE_CHECKING``.
        Its marker would be lost, or its request options sent.
    """
    scope = {
        parameter.__name__: parameter
        for parameter in (
            *getattr(owner, "__type_params__", ()),
            *getattr(fn, "__type_params__", ()),
        )
    }
    try:
        hints = get_type_hints(fn, localns=scope or None, include_extras=True)
    except UNRESOLVED:
        pass
    else:
        if not any(names_member(hint) for hint in hints.values()):
            return hints

    # One at a time, so that one failure does not lose the others. Python 3.14
    # reads a name in the class's scope, where an operation called `list` hides
    # the type. The text is then read in the module's. A decorator's module is
    # read too, and the module of the function it wraps wins. A class declared
    # in the owner's body fills a name that none of these has, and only its
    # classes do, so an operation hides nothing. A builtin's name is not one
    # that none has.
    nested   = {
        name: value for name, value in getattr(owner, "__dict__", {}).items()
        if isinstance(value, type) and not hasattr(builtins, name)
    }
    known    = {
        **nested,
        **getattr(fn, "__globals__", {}),
        **getattr(unwrap(fn), "__globals__", {}),
        **enclosed_names(fn),
        **scope,
    }
    texts    = written_annotations(fn)
    receiver = next(iter(signature_of(fn)), None)

    resolved: dict[str, Any] = {}
    for name, annotation in evaluated_annotations(fn).items():
        if name == receiver:
            continue
        for written in (annotation, texts[name]):
            try:
                hint = get_type_hints(
                    NamedAnnotation(written),
                    globalns       = known,
                    include_extras = True,
                )["annotation"]
            except UNRESOLVED:
                continue
            if not names_member(hint):
                resolved[name] = hint
                break
        else:
            if name != "return":
                raise DefinitionError(
                    f"{fn.__qualname__!r} annotates {name!r} as "
                    f"{texts[name]!r}, which cannot be resolved at runtime; "
                    f"import it outside TYPE_CHECKING, or add `from "
                    f"__future__ import annotations` if the class declares "
                    f"something of that name",
                )
    return resolved


def names_member(hint: Any) -> bool:
    """Return whether an annotation names a function or an operation.

    It does where a class declares an operation called ``list`` and a later
    annotation means the type.
    """
    if hasattr(type(hint), "__get__"):
        return True
    given = get_args(hint)
    if get_origin(hint) is Annotated:
        given = given[:1]
    return any(names_member(item) for item in given)


def written_annotations(fn: Callable[..., Any]) -> dict[str, Any]:
    """Return annotations as text where Python keeps it, or as they are."""
    if sys.version_info >= (3, 14):
        return get_annotations(fn, format=Format.STRING)
    return dict(fn.__annotations__)


def evaluated_annotations(fn: Callable[..., Any]) -> dict[str, Any]:
    """Return annotations evaluated as far as each can be."""
    if sys.version_info >= (3, 14):
        return get_annotations(fn, format=Format.FORWARDREF)
    return dict(fn.__annotations__)


def signature_of(fn: Callable[..., Any]) -> Mapping[str, Parameter]:
    """Return every parameter, without evaluating an annotation."""
    if sys.version_info >= (3, 14):
        return signature(fn, annotation_format=Format.STRING).parameters
    return signature(fn).parameters


def enclosed_names(fn: Callable[..., Any]) -> dict[str, Any]:
    """Return the names an annotation reads from an enclosing function.

    Only Python 3.14 keeps them.
    """
    annotate: Any = getattr(fn, "__annotate__", None)
    cells         = getattr(annotate, "__closure__", None) or ()
    if not cells:
        return {}
    names = annotate.__code__.co_freevars
    found: dict[str, Any] = {}
    for name, cell in zip(names, cells):
        # A name not yet assigned leaves its cell empty.
        with suppress(ValueError):
            if name != "__classdict__":
                found[name] = cell.cell_contents
    return found


def declared_arguments(fn: Callable[..., Any]) -> dict[str, Parameter]:
    """Return every parameter of a declaration after the first.

    The first stands for the component, whatever its name.

    Raises
    ------
    `DefinitionError`
        If there is none, or it can only be passed by keyword.
    """
    parameters = dict(signature_of(fn))
    first      = next(iter(parameters.values()), None)
    if first is None or first.kind not in (
        first.POSITIONAL_ONLY, first.POSITIONAL_OR_KEYWORD,
    ):
        raise DefinitionError(
            f"operation {fn.__qualname__!r} must take self as its first "
            f"parameter",
        )
    del parameters[first.name]
    return parameters


class NamedAnnotation:
    """Carries one annotation so `get_type_hints` can resolve it alone.

    `get_type_hints` resolves a whole object's annotations together, so a
    single unresolvable name loses all of them. Wrapping one annotation
    in its own object narrows the blast radius to that parameter.
    """

    def __init__(self, annotation: Any) -> None:
        self.__annotations__ = {"annotation": annotation}
