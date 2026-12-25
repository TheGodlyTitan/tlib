from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import AsyncGenerator


__all__ = (
    "ServiceGenerator",
)


type ServiceGenerator[T] = AsyncGenerator[T, None]
"""What a provider yields: one service, for one transaction."""
