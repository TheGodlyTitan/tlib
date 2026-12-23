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
    malformed path template, a `@resource` mounted on a `Client`, or an
    annotation that cannot be resolved all land here.
    """


class ConfigurationError(EndpointError):
    """A client is configured in a way that cannot serve a request.

    Raised for a missing host, a setting of the wrong kind, a transport
    mismatched to the execution mode, or use of a client that has already
    been closed.
    """
