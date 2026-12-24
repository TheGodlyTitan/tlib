"""Holds every exception the framework raises.

Nothing here needs the rest of the package at run time, so any layer may
raise from it. An SDK extends these rather than defining a parallel
hierarchy: `ScrydexNotFound(NotFoundError)` keeps `except NotFoundError`
working for callers who never heard of Scrydex.

Classes are grouped by what failed, since most are a docstring and they
are read as a hierarchy.
"""
from .base import EndpointError
from .configuration import (
    ConfigurationError,
    DefinitionError,
)
from .request import (
    RequestValidationError,
    RequestEncodingError,
    RequestError,
)
from .transport import (
    DeadlineExceededError,
    EndpointTimeoutError,
    TransportError,
)
from .status import (
    UnprocessableEntityError,
    AuthenticationError,
    InternalServerError,
    NotModifiedError,
    BadRequestError,
    HTTPStatusError,
    ForbiddenError,
    RateLimitError,
    ConflictError,
    NotFoundError,
)
from .response import (
    ResponseValidationError,
    ResponseDecodingError,
    ResponseError,
)
from .pagination import PaginationError
from .rules import (
    response_error,
    STATUS_ERRORS,
    check_errors,
    status_error,
    error_class,
    ErrorRule,
)


__all__ = (
    "UnprocessableEntityError",
    "ResponseValidationError",
    "RequestValidationError",
    "DeadlineExceededError",
    "ResponseDecodingError",
    "EndpointTimeoutError",
    "RequestEncodingError",
    "AuthenticationError",
    "InternalServerError",
    "ConfigurationError",
    "NotModifiedError",
    "BadRequestError",
    "DefinitionError",
    "HTTPStatusError",
    "PaginationError",
    "ForbiddenError",
    "RateLimitError",
    "TransportError",
    "response_error",
    "ConflictError",
    "EndpointError",
    "NotFoundError",
    "ResponseError",
    "STATUS_ERRORS",
    "RequestError",
    "check_errors",
    "status_error",
    "error_class",
    "ErrorRule",
)
