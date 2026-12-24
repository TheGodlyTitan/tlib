from __future__ import annotations

from .component import SyncComponent


__all__ = (
    "Resource",
)


class Resource[ModelT](SyncComponent):
    """A blocking component, mounted on a client or another component.

    Subclass it, set `PATH` or let the mount declare one, and declare
    operations with `@operation` and children with `@mount`. A mounted
    component receives its parent's bound path parameters, so it does not
    restate them.
    """
