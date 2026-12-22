"""The shared resource base. docs/reference/resources.md is its specification.

``Resource`` holds the five-declaration contract every resource in every
domain is built on. The two mixins beside it are what an endpoint that
serves a collection adds, and a resource that does not serve one does not
inherit them.
"""

from .base import Resource
from .collection import Collection, CollectionMixin, ExpansionCardsMixin
from .local import LocalResult

__all__ = (
    "Resource",
    "Collection",
    "CollectionMixin",
    "ExpansionCardsMixin",
    "LocalResult",
)
