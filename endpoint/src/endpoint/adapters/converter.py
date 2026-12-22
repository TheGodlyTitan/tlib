from __future__ import annotations
from typing import TYPE_CHECKING, runtime_checkable, Protocol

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
        """Return `value` as `target`, text read as the declared scalar.

        Raises
        ------
        `ResponseValidationError`
            If `value` does not satisfy `target`.
        """
        ...
