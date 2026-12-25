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
from inspect import isroutine, signature, unwrap
from types import CellType, FunctionType, SimpleNamespace
import builtins
import ast
import sys

from endpoint.errors import DefinitionError

if sys.version_info >= (3, 14):
    from annotationlib import (
        call_annotate_function,
        get_annotations,
        Format,
    )

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping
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
    inner         = unwrap(fn)
    marked, named = body_encoders(fn, owner, scope)
    source: Any   = fn
    module        = None
    if marked:
        scope.update(named)
        source = SimpleNamespace(
            __annotations__={**evaluated_annotations(fn), **marked},
        )
        module = inner.__globals__
    try:
        hints = get_type_hints(
            source, module, scope or None, include_extras=True,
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
    # not, so it hides nothing. A builtin's name is not one that none has.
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
        text  = texts.get(name, annotation)
        names = known
        # What a decorator wrote itself is read in its module as well.
        if open_names(annotation) != open_names(theirs.get(name)):
            names = {**getattr(fn, "__globals__", {}), **known}
        for written in (marked.get(name, annotation), text):
            try:
                hint = get_type_hints(
                    NamedAnnotation(written),
                    globalns       = names,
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


def body_encoders(
    fn:    Callable[..., Any],
    owner: type | None,
    scope: Mapping[str, Any],
) -> tuple[dict[str, str], dict[str, Any]]:
    """Return the annotations whose ``encoder=`` uses the class body, as text.

    ``from __future__ import annotations`` leaves text, which is read
    without the class body. Each such encoder is evaluated here instead, and
    the text names the result, which the second dictionary holds. Nothing
    else in an annotation is read in the body, so a method hides no type.
    """
    inner = unwrap(fn)
    flags = getattr(getattr(inner, "__code__", None), "co_flags", 0)
    if not flags & annotations.compiler_flag:
        return {}, {}

    module  = inner.__globals__
    outside = {**vars(builtins), **module}
    # Only a plain function comes before a name found outside the class.
    body    = {
        name: value for name, value in getattr(owner, "__dict__", {}).items()
        if isinstance(value, FunctionType) or name not in outside and (
            isinstance(value, staticmethod)
            or not hasattr(type(value), "__get__")
        )
    }
    # What an expression names may be a type, as in `partial(convert, date)`.
    inside  = {
        name: value for name, value in body.items()
        if name not in outside or isroutine(outside[name])
    }
    theirs  = evaluated_annotations(inner)

    marked: dict[str, str] = {}
    named:  dict[str, Any] = {}
    for name, text in evaluated_annotations(fn).items():
        # What a decorator wrote itself names nothing of the class.
        if not isinstance(text, str) or text != theirs.get(name):
            continue
        try:
            tree = ast.parse(text, mode="eval")
        except SyntaxError:
            continue
        for given in encoders(tree):
            names = body if isinstance(given.value, ast.Name) else inside
            code  = compile(ast.Expression(given.value), "<encoder>", "eval")
            if not any(
                isinstance(names.get(used), (FunctionType, staticmethod))
                for used in code.co_names
            ):
                continue
            # One the body's function does not suit is left to the module.
            found = None
            with suppress(Exception):
                found = eval(code, module, {**names, **scope})
            if callable(found):
                key          = f"__encoder_{len(named)}__"
                named[key]   = found
                given.value  = ast.Name(key, ast.Load())
                marked[name] = ast.unparse(tree)
    return marked, named


def encoders(node: ast.AST) -> Iterator[ast.keyword]:
    """Yield each ``encoder=`` that is evaluated with the annotation."""
    if isinstance(node, ast.keyword) and node.arg == "encoder":
        yield node
    elif not isinstance(node, ast.Lambda):
        for item in ast.iter_child_nodes(node):
            yield from encoders(item)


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
