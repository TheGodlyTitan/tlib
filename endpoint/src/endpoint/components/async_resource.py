from __future__ import annotations

from .async_component import AsyncComponent


__all__ = (
    "AsyncResource",
)


class AsyncResource[ModelT](AsyncComponent):
    """An awaited component, mounted on a client or another component.

    The async twin of `Resource`, declared with the same `@operation` and
    `@mount`.
    """
