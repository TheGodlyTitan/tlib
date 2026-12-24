"""Holds the descriptor that mounts one component beneath another.

`@mount` places a component on a client or on another component. A mount
needs no execution mode of its own: it returns a component, and that
component's own operations decide whether they block.
"""
from .declared import Mount
from .decorators import mount


__all__ = (
    "mount",
    "Mount",
)
