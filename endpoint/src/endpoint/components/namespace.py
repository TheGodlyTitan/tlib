from __future__ import annotations

from .component import SyncComponent


__all__ = (
    "Namespace",
)


class Namespace[ModelT](SyncComponent):
    """A blocking component mounted directly on a client.

    Subclass it, set `PATH` or let the mount declare one, and declare
    operations with `@operation` and children with `@resource`.
    """
