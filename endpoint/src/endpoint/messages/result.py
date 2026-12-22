from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from .response import Response


__all__ = (
    "Result",
)


@dataclass(frozen=True, slots=True)
class Result[T]:
    """A decoded value together with the response that carried it.

    Annotate an operation ``-> Result[Page]`` where a caller needs both
    the model and a header: a ``Link`` to the next page, an ``ETag``, a
    rate limit.
    """

    value:    T
    response: Response
