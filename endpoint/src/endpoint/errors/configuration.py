from __future__ import annotations

from .base import EndpointError


__all__ = (
    "ConfigurationError",
    "DefinitionError",
)


class DefinitionError(EndpointError):
    """An API declaration is malformed.

    Raised while a client or component subclass is being defined, or on
    the first call that reaches a broken declaration. A malformed path
    template or an annotation that cannot be resolved lands here. So does a
    `bind` that names a parameter no path declares, or changes one a mount
    fixed.
    """


class ConfigurationError(EndpointError):
    """A client is configured in a way that cannot serve a request.

    Raised for a missing host, a setting of the wrong kind, a transport
    mismatched to the execution mode, an adapter with no ``convert()`` for
    a body that is not JSON, or use of a client that has already been
    closed.
    """
