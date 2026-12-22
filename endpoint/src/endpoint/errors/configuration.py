from __future__ import annotations

from .base import EndpointError


__all__ = (
    "ConfigurationError",
    "DefinitionError",
)


class DefinitionError(EndpointError):
    """An API declaration is malformed.

    Raised while a `Client`, `Namespace` or `Resource` subclass is being
    defined, or on the first call that reaches a broken declaration. A
    path template naming a parameter no operation supplies, a `@resource`
    mounted on a `Client`, or two operations claiming the same name all
    land here.
    """


class ConfigurationError(EndpointError):
    """A client is configured in a way that cannot serve a request.

    Raised for a missing host, a transport mismatched to the execution
    mode, or use of a client that has already been closed.
    """
