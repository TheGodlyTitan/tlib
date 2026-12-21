"""Holds the rule that turns a declared signature into a request plan.

An operation declares its arguments as an ordinary Python signature. This
module decides, once per declaration, where each argument goes: into the
path, the query string, a header, or the body.

The rule has two halves, and the explicit half always wins:

1. A parameter annotated `Annotated[T, Query()]` -- or `Path`, `Header`,
   `Body` -- goes where its marker says.
2. An unannotated parameter whose name matches a ``{placeholder}``
   anywhere in the resolved path is a path parameter. One named ``body``
   is the body. Everything else is a query parameter.

Inference is the convenience; a marker is the contract. Every example in
``docs/operations.md`` writes markers, so inference never carries weight
an SDK cannot see.
"""
from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    get_type_hints,
    get_origin,
    Annotated,
    get_args,
)
from inspect import Parameter, signature
from dataclasses import dataclass

from .errors import (
    RequestValidationError,
    DefinitionError,
)
from .messages import RequestOptions
from .params import (
    Location,
    Param,
    Query,
    Body,
    Path,
)

if TYPE_CHECKING:
    from collections.abc import Container, Callable, Sequence, Mapping
    from typing import Any
    from .messages import PathTemplate


__all__ = (
    "BOUND_PARAM_NAMES",
    "annotated_marker",
    "BODY_PARAM_NAME",
    "NamedAnnotation",
    "resolve_marker",
    "names_options",
    "ArgumentSpec",
    "MARKER_NAMES",
    "plan_binding",
    "BindingPlan",
    "type_hints",
)


BOUND_PARAM_NAMES: frozenset[str] = frozenset({"self", "cls"})
"""Signature parameters that belong to the descriptor, not the request."""


BODY_PARAM_NAME = "body"
"""The parameter name inference reads as the request body."""


@dataclass(frozen=True, slots=True)
class ArgumentSpec:
    """One declared argument and where it goes in the request.

    Attributes
    ----------
    name : `str`
        The Python parameter name, which is also the keyword a caller
        may pass it under.
    wire : `str`
        The name sent to the API, after any alias or header
        normalisation.
    marker : `Param`
        The resolved marker, whether written by the SDK or inferred.
    default : `Any`
        The declared default, or `Parameter.empty` where the parameter is
        required.
    """

    name:    str
    wire:    str
    marker:  Param
    default: Any

    @property
    def is_required(self) -> bool:
        """Return whether a caller must supply this argument."""
        return self.default is Parameter.empty

    @property
    def location(self) -> Location:
        """Return the request component this argument targets."""
        return self.marker.location


@dataclass(frozen=True, slots=True)
class BindingPlan:
    """Every argument of one operation, grouped by destination.

    Built once when the operation is declared. Calling an operation reads
    this plan rather than re-inspecting the signature.

    Attributes
    ----------
    positional : `tuple[str, ...]`
        Parameter names in declaration order, so positional arguments at
        a call site map to the right names.
    options : `str` | `None`
        The parameter taking a `RequestOptions`, which configures the
        call and is not sent. `None` where the operation declares none.
    """

    positional: tuple[str, ...]
    path:       tuple[ArgumentSpec, ...]
    query:      tuple[ArgumentSpec, ...]
    headers:    tuple[ArgumentSpec, ...]
    body:       ArgumentSpec | None
    options:    str | None = None

    @property
    def specs(self) -> tuple[ArgumentSpec, ...]:
        """Return every argument spec, path first and body last."""
        ordered = [*self.path, *self.query, *self.headers]
        if self.body is not None:
            ordered.append(self.body)
        return tuple(ordered)

    def arguments(
        self,
        args:   Sequence[object],
        kwargs: Mapping[str, object],
        bound:  Container[str] = (),
    ) -> dict[str, object]:
        """Return one call's arguments as a name-to-value mapping.

        Positional arguments are matched to `positional` in order, then
        keyword arguments are merged over them. Declared defaults fill
        anything the caller omitted.

        Parameters
        ----------
        bound
            Path parameters the component already holds. One the caller
            omits is left out of the result, so the bound value stands.

        Raises
        ------
        `RequestValidationError`
            If more positional arguments are supplied than the operation
            declares, if a keyword is not a declared parameter, if one
            parameter is supplied twice, or if a required parameter is
            missing.
        """
        if len(args) > len(self.positional):
            raise RequestValidationError(
                f"operation takes {len(self.positional)} argument(s), "
                f"{len(args)} given",
            )

        values: dict[str, object] = dict(zip(self.positional, args))

        for name, value in kwargs.items():
            if name not in self.positional:
                known = ", ".join(self.positional) or "none"
                raise RequestValidationError(
                    f"unexpected argument {name!r}; declared: {known}",
                )
            if name in values:
                raise RequestValidationError(
                    f"argument {name!r} supplied both by position and by "
                    f"keyword",
                )
            values[name] = value

        missing: list[str] = []
        for spec in self.specs:
            if spec.name in values:
                continue
            if spec.location is Location.PATH and spec.wire in bound:
                continue
            if spec.is_required:
                missing.append(spec.name)
            else:
                values[spec.name] = spec.default

        if missing:
            listed = ", ".join(sorted(missing))
            raise RequestValidationError(
                f"missing required argument(s): {listed}",
            )

        return values


def plan_binding(
    fn:   Callable[..., Any],
    path: PathTemplate,
) -> BindingPlan:
    """Return the binding plan for one declared operation.

    Parameters
    ----------
    fn
        The decorated declaration. Its body is never called; only its
        signature and annotations are read.
    path
        The operation's path joined beneath its component's, so a
        parameter filling a parent's placeholder is still recognised.

    Raises
    ------
    `DefinitionError`
        If the signature declares ``*args`` or ``**kwargs``, if two
        parameters claim the body, or if a parameter is marked `Path` but
        matches no placeholder in `path`.
    """
    parameters = signature(fn).parameters
    hints      = type_hints(fn)

    specs:      list[ArgumentSpec] = []
    positional: list[str]          = []
    options:    str | None         = None
    for name, parameter in parameters.items():
        if name in BOUND_PARAM_NAMES:
            continue

        if parameter.kind in (Parameter.VAR_POSITIONAL, Parameter.VAR_KEYWORD):
            raise DefinitionError(
                f"operation {fn.__qualname__!r} declares {name!r}; an "
                f"operation's arguments must each be named",
            )

        positional.append(name)
        if names_options(hints.get(name)):
            if parameter.default is Parameter.empty:
                raise DefinitionError(
                    f"operation {fn.__qualname__!r} requires {name!r}; "
                    f"request options must default to None",
                )
            options = name
            continue

        marker = resolve_marker(
            name       = name,
            annotation = hints.get(name),
            path       = path,
            qualname   = fn.__qualname__,
        )
        specs.append(ArgumentSpec(
            name    = name,
            wire    = marker.wire_name(name),
            marker  = marker,
            default = parameter.default,
        ))

    bodies = [spec for spec in specs if spec.location is Location.BODY]
    if len(bodies) > 1:
        listed = ", ".join(spec.name for spec in bodies)
        raise DefinitionError(
            f"operation {fn.__qualname__!r} declares more than one body "
            f"parameter: {listed}",
        )

    return BindingPlan(
        positional = tuple(positional),
        path       = tuple(s for s in specs if s.location is Location.PATH),
        query      = tuple(s for s in specs if s.location is Location.QUERY),
        headers    = tuple(s for s in specs if s.location is Location.HEADER),
        body       = bodies[0] if bodies else None,
        options    = options,
    )


def resolve_marker(
    name:       str,
    annotation: Any,
    path:       PathTemplate,
    qualname:   str,
) -> Param:
    """Return the marker governing one parameter.

    An explicit marker inside `Annotated` is returned unchanged. Anything
    else is inferred by the rule this module's docstring states.

    Raises
    ------
    `DefinitionError`
        If an explicit `Path` marker names a placeholder `path` does not
        declare, which would silently become a query parameter.
    """
    explicit = annotated_marker(annotation)

    if explicit is not None:
        if explicit.location is Location.PATH:
            wire = explicit.wire_name(name)
            if wire not in path.params:
                declared = ", ".join(sorted(path.params)) or "none"
                raise DefinitionError(
                    f"{qualname!r} marks {name!r} as a path parameter, but "
                    f"{path.template!r} declares no {{{wire}}}; it declares: "
                    f"{declared}",
                )
        return explicit

    if name in path.params:
        return Path()

    if name == BODY_PARAM_NAME:
        return Body()

    return Query()


def names_options(annotation: Any) -> bool:
    """Return whether an annotation is `RequestOptions`, or allows one."""
    return annotation is RequestOptions or (
        RequestOptions in get_args(annotation)
    )


def annotated_marker(annotation: Any) -> Param | None:
    """Return the `Param` inside an `Annotated` hint, or `None`.

    Only the first marker is read. A hint that is not `Annotated`, or
    carries no `Param` in its metadata, returns `None`.
    """
    if get_origin(annotation) is not Annotated:
        return None

    for meta in get_args(annotation)[1:]:
        if isinstance(meta, Param):
            return meta
        if isinstance(meta, type) and issubclass(meta, Param):
            return meta()

    return None


MARKER_NAMES = ("Path(", "Query(", "Header(", "Body(")
"""Marker calls whose presence in an unresolved annotation is an error."""


def type_hints(fn: Callable[..., Any]) -> Mapping[str, Any]:
    """Return `fn`'s annotations with `Annotated` metadata preserved.

    Under ``from __future__ import annotations`` every annotation is a
    string until it is resolved, so a failure to resolve must not quietly
    hand back the strings: a `Query()` marker that stayed text would be
    read as no marker at all, and the parameter would silently become a
    query parameter.

    One unresolvable name therefore costs only its own annotation. Each
    is resolved separately, an unresolvable one is dropped so inference
    can still place the parameter, and an unresolvable one that visibly
    carries a marker raises instead.

    Raises
    ------
    `DefinitionError`
        If an annotation carrying a parameter marker cannot be resolved,
        which usually means the marker is imported only under
        ``TYPE_CHECKING``.
    """
    try:
        return get_type_hints(fn, include_extras=True)
    except (NameError, TypeError):
        pass

    raw      = dict(getattr(fn, "__annotations__", {}))
    resolved: dict[str, Any] = {}

    for name, annotation in raw.items():
        try:
            single = get_type_hints(
                NamedAnnotation(annotation),
                include_extras = True,
            )
        except (NameError, TypeError):
            if isinstance(annotation, str) and any(
                marker in annotation for marker in MARKER_NAMES
            ):
                raise DefinitionError(
                    f"{fn.__qualname__!r} annotates {name!r} as "
                    f"{annotation!r}, which cannot be resolved at runtime. "
                    f"A parameter marker must be importable outside "
                    f"TYPE_CHECKING, since binding reads it when the "
                    f"operation is first called",
                ) from None
            continue

        resolved[name] = single["annotation"]

    return resolved


class NamedAnnotation:
    """Carries one annotation so `get_type_hints` can resolve it alone.

    `get_type_hints` resolves a whole object's annotations together, so a
    single unresolvable name loses all of them. Wrapping one annotation
    in its own object narrows the blast radius to that parameter.
    """

    def __init__(self, annotation: Any) -> None:
        self.__annotations__ = {"annotation": annotation}
