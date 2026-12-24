from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

from endpoint.errors import DefinitionError
from endpoint.messages import query_scalar

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from .location import Location


__all__ = (
    "Param",
)


@dataclass(frozen=True, slots=True)
class Param:
    """Base marker describing where one argument goes and under what name.

    Attributes
    ----------
    alias : `str` | `None`
        The wire name, where it differs from the Python parameter name.
        `None` uses the parameter name; `Header` sends its underscores as
        hyphens.
    encoder : `Callable[[Any], str]` | `None`
        Renders one value as text, where the default rendering is not
        what the API reads. `Query` applies it to each item of a
        collection, or each value in a mapping; `Path` and `Header` give
        it the whole value. Ignored for a body, which a codec encodes.
    """

    alias:   str | None                  = None
    encoder: Callable[[Any], str] | None = field(default=None, kw_only=True)

    @property
    def location(self) -> Location:
        """Return the request component this marker targets.

        Every concrete marker overrides this; the base raises because a
        bare `Param` names no destination.
        """
        # style: ignore[property-io] -- an abstract hook, not I/O
        raise DefinitionError(
            f"{self!r} names no place in a request; mark the argument with "
            f"Path, Query, Header or Body",
        )

    def wire_name(self, python_name: str) -> str:
        """Return the name to send `python_name` under."""
        return self.alias or python_name

    def render(self, value: object) -> str:
        """Return one scalar as the text this marker sends."""
        if self.encoder is not None:
            return self.encoder(value)
        return query_scalar(value)
