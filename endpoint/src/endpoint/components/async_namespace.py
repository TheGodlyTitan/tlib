from __future__ import annotations

from .async_component import AsyncComponent


__all__ = (
    "AsyncNamespace",
)


class AsyncNamespace[ModelT](AsyncComponent):
    """An awaited component mounted directly on a client.

    The async twin of `Namespace`. Declare its operations with
    `@async_operation`; `@resource` mounts work unchanged.
    """
