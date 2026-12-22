"""Holds the descriptor that mounts one component beneath another.

`@namespace` mounts on a client and `@resource` beneath a component. A
mount needs no execution mode of its own: it returns a component, and
that component's own operations decide whether they block.
"""
from .mount import Mount
from .decorators import (
    namespace,
    resource,
)


__all__ = (
    "namespace",
    "resource",
    "Mount",
)
