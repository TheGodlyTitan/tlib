# naming: ignore[VIS002] -- the import rule is stated in terms of core/
"""The shared layer below the namespaces.

Holds what every game package inherits: the namespace bases, the resource
base, the page walk it carries, and the resources written once for the
games that share an endpoint family.

Nothing here is public. The import direction between this package, the
namespaces and the clients is recorded in ``docs/architecture.md``.
"""
from .resource import *
from .namespace import *
from .cards import *
from .expansions import *
from .products import *
from .client import *


__all__ = (
    "BaseResource",
    "ExpansionScopedResource",
    "stamped",
    "each",
    "PAGE_SIZE",
    "Namespace",
    "CardsResource",
    "ExpansionsResource",
    "ProductsResource",
    "NamespaceHost",
    "BaseClient",
    "TCGClient",
)
