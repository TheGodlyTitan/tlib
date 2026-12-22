from __future__ import annotations
from typing import TYPE_CHECKING, get_type_hints

from endpoint.errors import DefinitionError

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any


__all__ = (
    "NamedAnnotation",
    "MARKER_NAMES",
    "type_hints",
)


MARKER_NAMES = ("Path(", "Query(", "Header(", "Body(")
"""Marker calls whose presence in an unresolved annotation is an error."""


def type_hints(
    fn:    Callable[..., Any],
    owner: type | None = None,
) -> Mapping[str, Any]:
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

    Parameters
    ----------
    owner
        The class declaring `fn`. Its type parameters are in scope for an
        annotation, and `get_type_hints` alone does not see them.

    Raises
    ------
    `DefinitionError`
        If an annotation carrying a parameter marker cannot be resolved,
        which usually means the marker is imported only under
        ``TYPE_CHECKING``.
    """
    scope = {
        parameter.__name__: parameter
        for parameter in getattr(owner, "__type_params__", ())
    }
    try:
        return get_type_hints(fn, localns=scope or None, include_extras=True)
    except (NameError, TypeError):
        pass

    known = {**getattr(fn, "__globals__", {}), **scope}
    raw   = dict(getattr(fn, "__annotations__", {}))

    resolved: dict[str, Any] = {}

    for name, annotation in raw.items():
        try:
            single = get_type_hints(
                NamedAnnotation(annotation),
                globalns       = known,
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
