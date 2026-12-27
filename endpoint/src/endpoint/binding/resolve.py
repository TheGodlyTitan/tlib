from __future__ import annotations
from typing import TYPE_CHECKING, get_origin, Annotated, get_args, Union
from inspect import Parameter
from types import UnionType

from endpoint.errors import DefinitionError
from endpoint.adapters import open_alias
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
from .hints import (
    declared_arguments,
    UNRESOLVED,
    type_hints,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from typing import Any
    from endpoint.messages import PathTemplate


__all__ = (
    "annotated_marker",
    "check_wire_names",
    "check_options",
    "resolve_marker",
    "open_members",
    "names_options",
    "plan_binding",
)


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
        parameters claim the body, one wire name or the request options,
        if the options have a default that would be dropped, if a
        parameter is marked `Path` but matches no placeholder in `path`,
        or if an annotation cannot be resolved.
    """
    parameters = declared_arguments(fn)
    hints      = type_hints(fn, owner)

    specs:      list[ArgumentSpec] = []
    positional: list[str]          = []
    options:    str | None         = None
    for name, parameter in parameters.items():
        if parameter.kind in (Parameter.VAR_POSITIONAL, Parameter.VAR_KEYWORD):
            raise DefinitionError(
                f"operation {fn.__qualname__!r} declares {name!r}; an "
                f"operation's arguments must each be named",
            )

        if parameter.kind is not Parameter.KEYWORD_ONLY:
            positional.append(name)
        if names_options(hints.get(name)):
            check_options(fn.__qualname__, name, parameter.default, options)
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
    check_wire_names(specs, fn.__qualname__)

    return BindingPlan(
        name       = fn.__qualname__,
        accepted   = tuple(parameters),
        positional = tuple(positional),
        path       = tuple(s for s in specs if s.location is Location.PATH),
        query      = tuple(s for s in specs if s.location is Location.QUERY),
        headers    = tuple(s for s in specs if s.location is Location.HEADER),
        body       = bodies[0] if bodies else None,
        options    = options,
    )


def check_options(
    qualname: str,
    name:     str,
    default:  Any,
    earlier:  str | None,
) -> None:
    """Raise if an argument cannot carry an operation's request options.

    Parameters
    ----------
    default
        ``Parameter.empty`` where the argument has none.
    earlier
        The argument that already carries them, if one does.

    Raises
    ------
    `DefinitionError`
        If it is required, has a default that would be dropped, or is the
        second.
    """
    if default is Parameter.empty:
        raise DefinitionError(
            f"operation {qualname!r} requires {name!r}; "
            f"request options must default to None",
        )
    if not (
        default is None or default is ... or default == RequestOptions()
    ):
        raise DefinitionError(
            f"operation {qualname!r} gives {name!r} a default "
            f"that is never applied; request options must default "
            f"to None",
        )
    if earlier is not None:
        raise DefinitionError(
            f"operation {qualname!r} declares request options "
            f"twice, as {earlier!r} and {name!r}",
        )


def resolve_marker(
    name:       str,
    annotation: Any,
    path:       PathTemplate,
    qualname:   str,
) -> Param:
    """Return the marker governing one parameter.

    An explicit marker inside `Annotated` is returned unchanged, wherever a
    ``type`` alias or a union with `None` puts it. Anything
    else is inferred by the rule the `endpoint.binding` docstring states.

    Raises
    ------
    `DefinitionError`
        If an explicit `Path` marker names a placeholder `path` does not
        declare, which would silently become a query parameter, if a
        marker for the query is not a `Query`, if two members of a union
        each carry a marker, or if a ``type`` alias cannot be resolved.
    """
    try:
        explicit = annotated_marker(annotation)
    except DefinitionError as exc:
        raise DefinitionError(
            f"{qualname!r} annotates {name!r}: {exc}",
        ) from exc
    except UNRESOLVED as exc:
        raise DefinitionError(
            f"{qualname!r} annotates {name!r} with a type alias that cannot "
            f"be resolved at runtime: {exc}",
        ) from exc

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
        # Only a `Query` says how a list or a `None` is written.
        elif explicit.location is Location.QUERY and not isinstance(
            explicit, Query,
        ):
            raise DefinitionError(
                f"{qualname!r} annotates {name!r} with {explicit!r}, a query "
                f"marker which does not subclass Query",
            )
        return explicit

    if name in path.params:
        return Path()

    if name == BODY_PARAM_NAME:
        return Body()

    return Query()


def names_options(annotation: Any) -> bool:
    """Return whether an annotation is `RequestOptions`, or allows one."""
    try:
        members = [*open_members(annotation)]
    except UNRESOLVED:
        return False        # `resolve_marker` reports it.
    return any(
        names_options(get_args(member)[0])
        if get_origin(member) is Annotated else member is RequestOptions
        for member in members
    )


def open_members(annotation: Any) -> Iterator[Any]:
    """Yield each type an annotation allows, its aliases and unions opened."""
    opened = open_alias(annotation)
    if get_origin(opened) in (Union, UnionType):
        for member in get_args(opened):
            yield from open_members(member)
    else:
        yield opened


def annotated_marker(annotation: Any) -> Param | None:
    """Return the `Param` inside an `Annotated` hint, or `None`.

    Aliases are opened, and each member of a union is read. Only the first
    marker of one `Annotated` counts, and one outside an alias wins over
    one within.

    Raises
    ------
    `DefinitionError`
        If two members of a union each carry a marker.
    """
    found = [
        marker for member in open_members(annotation)
        if (marker := member_marker(member)) is not None
    ]
    if len(found) > 1:
        raise DefinitionError(
            f"{annotation!r} holds two parameter markers; write one around "
            f"the whole union",
        )
    return found[0] if found else None


def member_marker(member: Any) -> Param | None:
    """Return the `Param` one member of an annotation carries, or `None`."""
    if get_origin(member) is not Annotated:
        return None
    inner, *metadata = get_args(member)
    for meta in metadata:
        if isinstance(meta, Param):
            return meta
        if isinstance(meta, type) and issubclass(meta, Param):
            return meta()
    return annotated_marker(inner)


def check_wire_names(specs: list[ArgumentSpec], qualname: str) -> None:
    """Raise if two parameters are sent to one place under one name.

    Header names are compared without case. A query parameter that spreads
    into others sends no name of its own.

    Raises
    ------
    `DefinitionError`
        If two do, naming both.
    """
    taken: dict[tuple[Location, str], str] = {}
    for spec in specs:
        marker = spec.marker
        if spec.location is Location.BODY or (
            isinstance(marker, Query) and marker.spread
        ):
            continue
        is_header = spec.location is Location.HEADER
        wire      = spec.wire.lower() if is_header else spec.wire
        other     = taken.setdefault((spec.location, wire), spec.name)
        if other != spec.name:
            raise DefinitionError(
                f"operation {qualname!r} sends both {other!r} and "
                f"{spec.name!r} as the {spec.location} parameter "
                f"{spec.wire!r}",
            )
