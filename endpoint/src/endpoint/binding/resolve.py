from __future__ import annotations
from typing import TYPE_CHECKING, get_origin, Annotated, get_args
from inspect import Parameter, signature

from endpoint.errors import DefinitionError
from endpoint.messages import RequestOptions
from endpoint.params import (
    Location,
    Param,
    Query,
    Body,
    Path,
)

from .argument import ArgumentSpec
from .plan import BindingPlan
from .hints import type_hints

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from endpoint.messages import PathTemplate


__all__ = (
    "BOUND_PARAM_NAMES",
    "annotated_marker",
    "resolve_marker",
    "names_options",
    "plan_binding",
)


BOUND_PARAM_NAMES: frozenset[str] = frozenset({"self", "cls"})
"""Signature parameters that belong to the descriptor, not the request."""

BODY_PARAM_NAME = "body"
"""The parameter name inference reads as the request body."""


def plan_binding(
    fn:    Callable[..., Any],
    path:  PathTemplate,
    owner: type | None = None,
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
    owner
        The class declaring `fn`, whose type parameters it may name.

    Raises
    ------
    `DefinitionError`
        If the signature declares ``*args`` or ``**kwargs``, if two
        parameters claim the body, or if a parameter is marked `Path` but
        matches no placeholder in `path`.
    """
    parameters = signature(fn).parameters
    hints      = type_hints(fn, owner)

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
