"""Resolving a dotted key against a model's fields."""
from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    TypeAliasType,
    get_origin,
    Annotated,
    get_args,
    Union,
)
from difflib import get_close_matches
from types import NoneType, UnionType

from scrydex.errors import QueryError

from .field import Field

if TYPE_CHECKING:
    from typing import Any
    from pydantic import BaseModel


__all__ = (
    "resolve",
)


def resolve(model: type[BaseModel], key: str) -> Field:
    """Return a dotted key as a resolved `Field`.

    Raises
    ------
    `QueryError`
        If a segment names no field, if a segment before the last is not a
        sub-model, or if the path crosses more than one list.
    """
    parts = tuple(key.split("."))
    current: Any = model
    list_at: int | None = None

    for index, part in enumerate(parts):
        fields = getattr(current, "model_fields", None)
        if fields is None:
            reached = ".".join(parts[:index])
            raise QueryError(
                f"{reached} holds no sub-fields, so {part!r} cannot be "
                f"searched through it",
                field=key,
            )
        if part not in fields:
            raise QueryError(
                f"{getattr(current, "__name__", current)} has no field "
                f"{part!r}",
                field=key,
                suggestions=get_close_matches(part, list(fields)),
            )

        current, crossed = unwrap(fields[part].annotation)
        if crossed:
            if list_at is not None:
                raise QueryError(
                    "a path crossing two lists cannot be searched",
                    field=key,
                )
            list_at = index

    return Field(parts, current, list_at)


def unwrap(annotation: Any) -> tuple[Any, bool]:
    """Return an annotation with one level of list, `None` and `Annotated`
    taken off.

    Returns
    -------
    `tuple[Any, bool]`
        The leaf annotation, and whether a list was crossed to reach it. An
        annotation of another shape comes back untouched.
    """
    ann     = annotation
    crossed = False

    while True:
        origin = get_origin(ann)

        if origin is Annotated:
            ann = get_args(ann)[0]
        elif origin in (Union, UnionType):
            named = [a for a in get_args(ann) if a is not NoneType]
            if len(named) != 1:
                return annotation, crossed
            ann = named[0]
        elif not crossed and is_list(ann):
            args = get_args(ann)
            if not args:
                return annotation, crossed
            ann     = args[0]
            crossed = True
        else:
            return ann, crossed


def is_list(annotation: Any) -> bool:
    """Return whether the annotation is a list, including through an alias."""
    origin = get_origin(annotation)
    if origin is list:
        return True
    # `ListOrEmpty[T]` and `StrList` are PEP 695 aliases over a list, so the
    # list is in the alias body rather than in the origin.
    if isinstance(origin, TypeAliasType):
        inner = origin.__value__
        while get_origin(inner) is Annotated:
            inner = get_args(inner)[0]
        return get_origin(inner) is list
    return False
