from __future__ import annotations
from typing import Self
from dataclasses import dataclass
from urllib.parse import unquote


__all__ = (
    "ApiPath",
)


RESOURCES = frozenset({"cards", "expansions", "sealed", "listings"})
"""The segments that name a kind of record."""


@dataclass(frozen=True, slots=True)
class ApiPath:
    """What one API path asks for.

    A path is ``/{tcg}/v1[/{language}]/{resource}[/{id}[/{resource}]]``.

    Attributes
    ----------
    resource : `str`
        The last resource named, which is the kind of record answered.
    id : `str`
        The last ID named. Empty for a whole collection, and the parent's
        for a nested one such as ``expansions/{id}/cards``.
    language : `str` | `None`
        `None` where the path asks for every language.
    is_collection : `bool`
        Whether the path answers in pages.
    """

    tcg:           str
    resource:      str
    id:            str
    language:      str | None
    is_collection: bool

    @classmethod
    def parse(cls, path: str) -> Self:
        """Return the parts of `path`, their URL encoding removed."""
        parts    = [unquote(part) for part in path.strip("/").split("/")]
        tail     = parts[2:]
        language = None
        if len(tail) > 1 and tail[0] not in RESOURCES and tail[1] in RESOURCES:
            language, *tail = tail

        resources, ids = tail[0::2], tail[1::2]
        return cls(
            tcg           = parts[0],
            resource      = resources[-1] if resources else "",
            id            = ids[-1] if ids else "",
            language      = language,
            is_collection = len(tail) % 2 == 1,
        )
