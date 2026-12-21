"""One game's client. docs/reference/clients.md "Why a hierarchy"."""

from __future__ import annotations

from typing import ClassVar

from .base import AbstractClient

__all__ = ("DomainClient",)


class DomainClient(AbstractClient):
    """The shared shape of a one-game client. Abstract.

    It exists so domain two is a subclass rather than a copy: a domain
    client is not a reimplementation, it is the same resources behind a
    narrower surface. All of that surface is inherited, so what a domain
    client adds is its path segment and its resources.
    """

    domain: ClassVar[str]
