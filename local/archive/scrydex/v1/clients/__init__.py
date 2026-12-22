"""The surface stratum. docs/reference/clients.md is its specification.

``AbstractClient`` owns the lifecycle, ``DomainClient`` the per-game shape,
``Scrydex`` composes every domain the package implements, and a domain
client exposes only its own resources. The two abstract classes are
exported because clients.md says they are importable and documented: they
are meant to be inherited rather than instantiated, which is not the same
as being private.
"""

from .base import AbstractClient
from .domain import DomainClient
from .pokemon import PokemonClient, PokemonNamespace
from .scrydex import Scrydex

__all__ = (
    "AbstractClient",
    "DomainClient",
    "PokemonClient",
    "PokemonNamespace",
    "Scrydex",
)
