from __future__ import annotations

from .async_component import AsyncComponent


__all__ = (
    "AsyncResource",
)


class AsyncResource[ModelT](AsyncComponent):
    """An awaited component mounted beneath a namespace or resource.

    The async twin of `Resource`.
    """
