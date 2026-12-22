from __future__ import annotations

from .component import SyncComponent


__all__ = (
    "Resource",
)


class Resource[ModelT](SyncComponent):
    """A blocking component mounted beneath a namespace or resource.

    Identical to `Namespace` in every way but where it may be mounted. A
    resource receives its parent's bound path parameters, so it does not
    restate them.
    """
