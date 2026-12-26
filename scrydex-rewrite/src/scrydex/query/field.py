from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

from .kind import Kind

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "Field",
)


@dataclass(frozen=True, slots=True)
class Field:
    """A field path resolved against the model being searched.

    Attributes
    ----------
    path : `tuple[str, ...]`
        The dotted key, split, such as ``("expansion", "id")``.
    annotation : `Any`
        The leaf field's annotation, with one level of `list[...]` and
        ``| None`` removed.
    list_at : `int` | `None`
        The index in `path` of the segment the API sends as a list, or
        `None` where the whole path is scalar.
    """

    path:       tuple[str, ...]
    annotation: Any
    list_at:    int | None = None

    @property
    def name(self) -> str:
        """Return the dotted field path used by the API."""
        return ".".join(self.path)

    @property
    def kind(self) -> Kind:
        """Return the kind of value the leaf holds."""
        return Kind.of(self.annotation)
