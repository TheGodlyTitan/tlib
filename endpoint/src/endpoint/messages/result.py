from __future__ import annotations
from typing import TYPE_CHECKING, Generic, TypeVar
from dataclasses import dataclass

if TYPE_CHECKING:
    from .response import Response


__all__ = (
    "Result",
)


# Declared covariant by hand: from Python 3.13 a frozen dataclass has
# `__replace__`, which makes pyright infer an invariant parameter, and then
# `.items()` on a `Result[Page]` listing does not type.
T = TypeVar("T", covariant=True)  # typing: ignore[module-typevar] PEP 695


@dataclass(frozen=True, slots=True)
class Result(Generic[T]):
    """A decoded value together with the response that carried it.

    Annotate an operation ``-> Result[Page]`` where a caller needs both
    the model and a header: a ``Link`` to the next page, an ``ETag``, a
    rate limit.
    """

    value:    T
    response: Response
