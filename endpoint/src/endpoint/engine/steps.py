from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Generator, Callable
    from typing import Any


__all__ = (
    "Steps",
    "Step",
)


type Step = Callable[[], Any]
"""One action the engine asks its driver to perform."""

type Steps[T] = Generator[Step, Any, T]
"""A generator of steps, resumed with each step's result."""
