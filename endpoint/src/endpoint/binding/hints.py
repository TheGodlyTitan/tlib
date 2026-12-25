from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    get_type_hints,
    get_origin,
    ForwardRef,
    Annotated,
    get_args,
)
from contextlib import suppress
from itertools import product
from inspect import signature, unwrap
from types import CellType, FunctionType
import builtins
import sys

from endpoint.errors import DefinitionError

if sys.version_info >= (3, 14):
    from annotationlib import (
        call_annotate_function,
        get_annotations,
        Format,
    )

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
    inner = unwrap(fn)
    body  = marker_names(owner, getattr(inner, "__globals__", {}))
    try:
        hints = get_type_hints(
            fn, localns={**body, **scope} or None, include_extras=True,
        )
    except UNRESOLVED:
        pass
    else:
        if not any(names_member(hint) for hint in hints.values()):
            return hints

    # One at a time, so that one failure does not lose the others. Python 3.14
    # reads a name in the class's scope, where an operation called `list` hides
    # the type. The text is then read in the module's, which for a decorated
    # function is that of the function itself. A class or alias declared in the
    # owner's body fills a name that none of these has, and an operation does
    # not, so it hides nothing. A builtin's name is not one that none has. What
    # a marker may name in the body comes first, unless that gives no type.
    nested   = {
        name: value for name, value in getattr(owner, "__dict__", {}).items()
        if not hasattr(type(value), "__get__") and not hasattr(builtins, name)
    }
    known    = {
        **nested,
        **getattr(inner, "__globals__", {}),
        **enclosed_names(fn),
        **scope,
    }
    texts    = written_annotations(fn)
    theirs   = evaluated_annotations(inner)
    receiver = next(iter(signature_of(fn)), None)

    resolved: dict[str, Any] = {}
    for name, annotation in evaluated_annotations(fn).items():
        if name == receiver:
            continue
        # A decorator may add one that Python keeps no text for.
        text   = texts.get(name, annotation)
        scopes = [{**known, **body, **scope}, known]
        # What a decorator wrote itself is read in its module as well.
        if open_names(annotation) != open_names(theirs.get(name)):
            scopes = [{**getattr(fn, "__globals__", {}), **known}]
        for written, names in product((annotation, text), scopes):
            try:
                hint = get_type_hints(
                    NamedAnnotation(written),
                    globalns       = names,
                    # Separate locals force 3.12 to reread cached ForwardRefs.
                    localns        = {},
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
                    f"{text!r}, which cannot be resolved at runtime; "
                    f"import it outside TYPE_CHECKING, or add `from "
                    f"__future__ import annotations` if the class declares "
                    f"something of that name",
                )
    return resolved


def marker_names(
    owner:  type | None,
    module: Mapping[str, Any],
) -> dict[str, Any]:
    """Return class functions available to a marker in a text annotation.

    Plain functions take precedence unless they hide a builtin type.
    A static method fills only a name missing outside the class.
    """
    found: dict[str, Any] = {}
    for name, value in getattr(owner, "__dict__", {}).items():
        if isinstance(value, FunctionType):
            if not isinstance(getattr(builtins, name, None), type):
                found[name] = value
        elif isinstance(value, staticmethod):
            if name not in module and not hasattr(builtins, name):
                found[name] = value
    return found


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


def open_names(hint: Any) -> list[str]:
    """Return each text in an annotation that Python has yet to evaluate."""
    if isinstance(hint, str):
        return [hint]
    if isinstance(hint, ForwardRef):
        return [hint.__forward_arg__]
    return [name for item in get_args(hint) for name in open_names(item)]


def written_annotations(fn: Callable[..., Any]) -> dict[str, Any]:
    """Return annotations as text where Python keeps it, or as they are."""
    if sys.version_info >= (3, 14):
        return get_annotations(fn, format=Format.STRING)
    return dict(fn.__annotations__)


def evaluated_annotations(fn: Callable[..., Any]) -> dict[str, Any]:
    """Return annotations evaluated as far as each can be.

    A member of the class body that hides a type is passed over, as an
    operation called ``list`` does.
    """
    if sys.version_info >= (3, 14):
        annotate: Any = getattr(fn, "__annotate__", None)
        if not hides_a_type(annotate):
            return get_annotations(fn, format=Format.FORWARDREF)

        found = call_annotate_function(
            without_members(annotate, enclosed_names(fn)),
            Format.FORWARDREF,
            owner=fn,
        )
        try:
            given = fn.__annotations__
        except Exception:
            return found
        # Python has read these already, and a decorator may have changed some.
        return {
            name: found.get(name, value) if names_member(value) else value
            for name, value in given.items()
        }
    return dict(getattr(fn, "__annotations__", {}))


def hides_a_type(annotate: Any) -> bool:
    """Return whether a member of the class body spoils an annotation.

    One such failure makes `annotationlib` read every annotation of the
    function without the class body.
    """
    if sys.version_info >= (3, 14):
        if not isinstance(annotate, FunctionType):
            return False
        code = annotate.__code__
        if "__classdict__" not in code.co_freevars:
            return False

        # A name that is nowhere stands for itself, so it is no failure.
        names = {
            **{name: ForwardRef(name) for name in code.co_names},
            **vars(builtins),
            **annotate.__globals__,
        }
        read = rebuilt(annotate, names, annotate.__closure__)
        try:
            found = read(Format.VALUE)
        except Exception:
            return True
        return any(names_member(hint) for hint in found.values())
    return False


def without_members(annotate: Any, enclosed: Mapping[str, Any]) -> Any:
    """Return an ``__annotate__`` whose class body hides no type.

    A function of the body stays unless its name is a type's outside, since
    a marker may name it.
    """
    outside = {**vars(builtins), **annotate.__globals__, **enclosed}
    cells   = list(annotate.__closure__)
    at      = annotate.__code__.co_freevars.index("__classdict__")
    body    = {
        name: value for name, value in cells[at].cell_contents.items()
        if not hasattr(type(value), "__get__")
        or (callable(value) and not isinstance(outside.get(name), type))
    }
    cells[at] = CellType(body)
    return rebuilt(annotate, annotate.__globals__, tuple(cells))


def rebuilt(
    annotate: Any,
    names:    dict[str, Any],
    closure:  tuple[CellType, ...] | None,
) -> Any:
    """Return an ``__annotate__`` that reads its names from elsewhere."""
    return FunctionType(
        annotate.__code__,
        names,
        annotate.__name__,
        annotate.__defaults__,
        closure,
    )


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
