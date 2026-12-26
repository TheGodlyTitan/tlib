from __future__ import annotations
from typing import (
    runtime_checkable,
    TYPE_CHECKING, 
    Protocol
)

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "ModelConverter",
)


@runtime_checkable
class ModelConverter(Protocol):
    """Builds a model from plain values some codec already decoded.

    Separate from `ResponseAdapter` because only a body that is not JSON
    needs it. Every adapter shipped here provides both.
    """

    def convert(self, value: Any, target: Any) -> Any:
        """Return `value` as `target`.

        A text format gives every scalar as text. Whether it is read as
        the declared type is the adapter's choice: `StdlibAdapter`
        leaves an `int`, `float` or `bool` as the string it was.

        Raises
        ------
        `ResponseValidationError`
            If `value` does not satisfy `target`.
        """
        ...
