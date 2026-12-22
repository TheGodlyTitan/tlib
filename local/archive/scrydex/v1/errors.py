from __future__ import annotations

from typing import Any

__all__ = (
    "ScrydexError",
    "APIError",
    "AuthenticationError",
    "AuthorizationError",
    "NotFoundError",
    "RateLimitError",
    "CreditCapError",
    "ServerError",
    "PaginationError",
    "HTTPError",
    "TimeoutError",
    "CacheError",
    "ModelError",
    "ModelValidationError",
    "UsageError",
    "UsageLimitError",
    "FeatureUnavailableError",
    "ConfigError",
)


class ScrydexError(Exception):
    """Root of every exception the SDK raises."""


class APIError(ScrydexError):
    """The API answered, and the answer was a failure."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class AuthenticationError(APIError):
    """401. The API key or team ID is not accepted."""


class AuthorizationError(APIError):
    """403. The credentials are valid and the access is not granted."""


class NotFoundError(APIError):
    """404. No such resource."""


class RateLimitError(APIError):
    """429, after the transport's retries are exhausted."""


class CreditCapError(APIError):
    """403 carrying ``CREDIT_CAP_HIT``. The account credit cap stopped it."""


class ServerError(APIError):
    """5xx."""


class PaginationError(APIError):
    """The pagination metadata is inconsistent, which is the API answering badly."""


# ``HTTPError`` shadows an ``httpx`` name and ``TimeoutError`` shadows a
# builtin, for the rest of this module and in any module that imports them
# unqualified. Both names are what errors.md specifies, so they stay: raise
# and catch them through the qualified module, as ``errors.TimeoutError``,
# and never ``from .errors import *`` inside the package.
class HTTPError(ScrydexError):
    """The request never completed, so the API never answered."""

    def __init__(self, message: str, *, cause: BaseException | None = None) -> None:
        super().__init__(message)
        self.cause = cause


class TimeoutError(HTTPError):
    """The request did not complete inside the configured timeout."""


class CacheError(ScrydexError):
    """Local storage failed."""

    def __init__(self, message: str, *, operation: str | None = None) -> None:
        super().__init__(message)
        self.operation = operation


class ModelError(ScrydexError):
    """A response could not be turned into a model."""


class ModelValidationError(ModelError):
    """A response the model could not parse. The response is kept in the cache."""

    def __init__(
        self,
        message: str,
        *,
        raw_data: Any = None,
        validation_error: BaseException | None = None,
        model: type | None = None,
    ) -> None:
        super().__init__(message)
        self.raw_data = raw_data
        self.validation_error = validation_error
        self.model = model


class UsageError(ScrydexError):
    """The SDK refused to send. No request was made and no credit was spent."""


class UsageLimitError(UsageError):
    """The request would exceed the credit budget."""

    def __init__(
        self,
        message: str,
        *,
        limit: int | None = None,
        consumed: int | None = None,
        available: int | None = None,
        cost: int | None = None,
    ) -> None:
        super().__init__(message)
        self.limit = limit
        self.consumed = consumed
        self.available = available
        self.cost = cost


class FeatureUnavailableError(UsageError):
    """The plan does not include the endpoint."""

    def __init__(
        self,
        message: str,
        *,
        feature: Any = None,
        plan: Any = None,
        required_plan: Any = None,
    ) -> None:
        super().__init__(message)
        self.feature = feature
        self.plan = plan
        self.required_plan = required_plan


class ConfigError(ScrydexError):
    """Bad or missing configuration."""

    def __init__(self, message: str, *, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field
