from __future__ import annotations
from typing import ClassVar
from pathlib import PurePosixPath, PureWindowsPath

from pydantic import (
    ConfigDict,
    BaseModel,
)

from lib.enums import ContentScope


__all__ = (
    "ContentModel",
    "ContentEntity",
    "lowercase_slug",
    "as_list",
    "relative_path",
)


# ── Shared Validators ─────────────────────────────────────────────────────────

def lowercase_slug(value: object) -> object:
    """
    Lowercase and strip a string slug before an enum is constructed
    from it.

    Parameters
    ----------
    value : `object`
        The raw field value.

    Returns
    -------
    `object`
        The cleaned string, or the value unchanged if it wasn't one.
    """
    return value.strip().lower() if isinstance(value, str) else value


def as_list(value: object, field: str) -> list:
    """
    Normalise a YAML list field, treating null as empty and rejecting
    anything that isn't a list.

    v1 repeated this shape in four separate validators, each with its
    own slightly different message.

    Parameters
    ----------
    value : `object`
        The raw field value.
    field : `str`
        The field's name, used in the error message.

    Returns
    -------
    `list`
        The list, or an empty list if the value was None.

    Raises
    ------
    `ValueError`
        If the value is neither None nor a list.
    """
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(
            f"{field} must be a list, got {type(value).__name__}: {value!r}"
        )
    return value


def relative_path(value: str, field: str) -> str:
    """
    Validate a path read out of the YAML data as a safe relative
    path.

    Data files name their own children — `expansions_dir` on a
    series, `cards_file` on a set — and those values are joined onto
    the content root. v1 joined them blind, so an absolute path or
    one climbing out with `..` would read a file from anywhere on
    disk. Both forms are rejected here, at parse time, before a path
    is ever built.

    Parameters
    ----------
    value : `str`
        The raw path value.
    field : `str`
        The field's name, used in the error message.

    Returns
    -------
    `str`
        The path with surrounding whitespace and any trailing
        separator stripped.

    Raises
    ------
    `ValueError`
        If the value is blank, absolute, rooted, drive-qualified, or
        contains a `..` segment.
    """
    cleaned = value.strip().replace("\\", "/").rstrip("/")
    if not cleaned:
        raise ValueError(f"{field} must not be blank")

    posix   = PurePosixPath(cleaned)
    windows = PureWindowsPath(value.strip())

    if posix.is_absolute() or windows.is_absolute() or windows.drive:
        raise ValueError(
            f"{field} must be relative to the content root, got {value!r}"
        )
    if ".." in posix.parts:
        raise ValueError(
            f"{field} must not climb outside the content root, got {value!r}"
        )

    return cleaned


# ── Models ────────────────────────────────────────────────────────────────────

class ContentModel(BaseModel):
    """
    Base for every model parsed out of the content YAML.

    Sets one shared model config so behaviour can't drift between the
    five entity models, and keeps hold of unrecognised keys rather
    than dropping them.

    That last point matters. v1 used Pydantic's default `extra=
    "ignore"`, which silently discarded any key the model didn't
    declare — so `is_secret` on 47 cards, `secret` (a typo) on two
    more, `series_id` on one expansion and `sync` on two sets all
    parsed cleanly and vanished. `extra="allow"` keeps them, and
    `unknown_fields` lets the manager warn about each one without
    failing the sync. `extra="forbid"` would have been the stricter
    choice, but it would reject the data as it stands today.
    """

    model_config = ConfigDict(
        extra="allow",
        str_strip_whitespace=True,
    )

    @property
    def unknown_fields(self) -> tuple[str, ...]:
        """
        Keys present in the YAML that this model doesn't declare.

        Returns
        -------
        `tuple[str, ...]`
            The unrecognised key names, sorted.
        """
        return tuple(sorted(self.__pydantic_extra__ or ()))

    def to_row(self, exclude: set[str] | None = None, **overrides: object) -> dict:
        """
        Dump this model into a dict of column values for the
        repository layer.

        Extra keys captured by `extra="allow"` are never included —
        only declared fields — so an unknown YAML key can't reach a
        repository and blow up as an unexpected keyword argument.

        Parameters
        ----------
        exclude : `set[str]` | `None`
            Field names to leave out, typically the ones handled
            separately (nested children, the ID itself).
        **overrides
            Extra column values to merge in, overriding any dumped
            field of the same name.

        Returns
        -------
        `dict`
            The column values.
        """
        values = self.model_dump(
            exclude=exclude,
            exclude_none=False,
        )
        for key in self.unknown_fields:
            values.pop(key, None)

        return values | overrides


class ContentEntity(ContentModel):
    """
    Base for the four models that carry an ID and occupy a level of
    the content tree.

    Binding the scope to the model removes v1's parallel `kind: str`
    argument, which was threaded by hand through `_validate_or_skip`
    and `_check_unique` and defaulted to `""`.

    Attributes
    ----------
    id : `str`
        The entity's unique ID, unique across the whole tree for its
        scope.
    """

    SCOPE: ClassVar[ContentScope]

    id: str

    @property
    def scope(self) -> ContentScope:
        """
        The scope this entity belongs to.

        Returns
        -------
        `ContentScope`
            This model's declared scope.
        """
        return type(self).SCOPE

    @property
    def label(self) -> str:
        """
        A short human-readable identifier for log messages.

        Returns
        -------
        `str`
            The entity's name and ID, e.g. "Base Set (base1)".
        """
        name = getattr(self, "name", None)
        return f"{name} ({self.id})" if name else self.id
