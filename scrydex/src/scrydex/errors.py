"""SDK exceptions with no runtime imports from other SDK modules.

Notes
-----
``docs/errors.md`` gives examples of catching API failures.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import Sequence
    from pydantic import (
        ValidationError,
        BaseModel,
    )
    from .storage import Migration
    from .account import Plan


__all__ = (
    "ScrydexException",
    "ConfigError",
    "APIError",
    "StorageError",
    "ModelError",
    "LibraryError",
    "NotFoundError",
    "AuthenticationError",
    "AuthorizationError",
    "CreditCapError",
    "ServerError",
    "RateLimitError",
    "PlanAccessError",
    "UnknownPlanError",
    "LocalOnlyError",
    "UnsupportedLanguageError",
    "UnsupportedResourceError",
    "QueryError",
    "StorageRequiredError",
    "StorageMigrationError",
    "ModelValidationError",
    "WebhookError",
    "WebhookSignatureError",
    "ImageError",
)


# ── Base Errors ──────────────────────────────────────────────────────────────

class ScrydexException(Exception):
    """Base class for SDK-defined exceptions."""


class ConfigError(ScrydexException):
    """A configuration loading failure.

    Invalid model fields raise `pydantic.ValidationError` directly.
    """


class APIError(ScrydexException):
    """Base class for API failures, including local lookup misses.

    Transport failures propagate as `httpx` exceptions.

    Attributes
    ----------
    status_code : `int` | `None`
        HTTP status, or `None` if omitted and the subclass has no default.
    """

    status_code: int | None = None

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        # An omitted status preserves the subclass default.
        if status_code is not None:
            self.status_code = status_code


class StorageError(ScrydexException):
    """Base class for local storage failures."""


class ModelError(ScrydexException):
    """Base for failures to turn a response into a model."""


class WebhookError(ScrydexException):
    """Base class for rejected webhook deliveries."""


class LibraryError(ScrydexException):
    """Base class for local refusals before the requested operation runs."""


# ── API Errors ───────────────────────────────────────────────────────────────

class NotFoundError(APIError):
    """A missing resource (HTTP 404 or a local lookup miss).

    A 404 is not cached. A local client cannot fetch a missing record.

    Attributes
    ----------
    tcg : `str`
        API path prefix, such as ``pokemon`` or ``account``.
    resource : `str`
        Resource path segment, such as ``cards``.
    id : `str`
        Requested ID, empty when absent from the path.
    """

    status_code = 404

    def __init__(self, tcg: str, resource: str, id: str) -> None:
        self.tcg      = tcg
        self.resource = resource
        self.id       = id

        super().__init__(f"No {tcg} {resource} found with ID {id!r}")


class AuthenticationError(APIError):
    """An authentication failure (HTTP 401).

    The response does not distinguish a bad API key from a bad team ID.

    Attributes
    ----------
    path : `str`
        Requested API path.
    message : `str`
        API error message or fallback response text.
    """

    status_code = 401

    def __init__(self, path: str, message: str) -> None:
        self.path    = path
        self.message = message

        super().__init__(f"GET {path} -> 401: {message}")


class AuthorizationError(APIError):
    """A refusal to authorize the request (HTTP 403).

    Attributes
    ----------
    path : `str`
        Requested API path.
    message : `str`
        API error message or fallback response text.
    code : `str`
        Reason code, empty when absent from the response.
    """

    status_code = 403

    def __init__(self, path: str, message: str, code: str = "") -> None:
        self.path    = path
        self.message = message
        self.code    = code

        detail = f"{code}: {message}" if code else message
        super().__init__(f"GET {path} -> 403: {detail}")


class CreditCapError(AuthorizationError):
    """An account credit cap refusal (HTTP 403, ``CREDIT_CAP_HIT``).

    The cap applies to the account and persists across requests.
    """


class ServerError(APIError):
    """A server failure (HTTP 5xx) reported without a retry.

    Attributes
    ----------
    path : `str`
        Requested API path.
    status_code : `int`
        HTTP status returned by the server.
    message : `str`
        API error message or fallback response text.

    Notes
    -----
    ``docs/http.md`` lists the retry conditions.
    """

    def __init__(self, path: str, status_code: int, message: str) -> None:
        self.path        = path
        self.status_code = status_code
        self.message     = message

        super().__init__(f"GET {path} -> {status_code}: {message}")


class RateLimitError(APIError):
    """A request rate limit (HTTP 429).

    Retries stop when the retry budget runs out or ``Retry-After`` exceeds
    `scrydex.api.utils.BACKOFF_CEILING`.

    Attributes
    ----------
    path : `str`
        Requested API path.
    message : `str`
        API error message or fallback response text.
    retry_after : `float` | `None`
        Requested delay in seconds, or `None` for a missing or unreadable
        ``Retry-After`` header. Past dates and negative delays give zero.
    """

    status_code = 429

    def __init__(
        self,
        path:        str,
        message:     str,
        retry_after: float | None = None,
    ) -> None:
        self.path        = path
        self.message     = message
        self.retry_after = retry_after

        super().__init__(f"GET {path} -> 429: {message}")


# ── Library Errors ───────────────────────────────────────────────────────────

class PlanAccessError(LibraryError):
    """A request for features unavailable on the account's plan.

    An empty result for an available feature is valid.

    Attributes
    ----------
    features : `tuple[str, ...]`
        Names of the requested features the plan excludes.
    plan : `Plan`
        Account plan used for the check.
    """

    def __init__(self, features: tuple[str, ...], plan: Plan) -> None:
        self.features = features
        self.plan     = plan

        named = " and ".join(str(feature) for feature in features)
        super().__init__(f"the {plan} plan does not include {named}")


class UnknownPlanError(LibraryError):
    """An unrecognized credit allowance with no explicit plan configured.

    Attributes
    ----------
    monthly_credits : `int`
        Monthly allowance in credits reported by the API.
    """

    def __init__(self, monthly_credits: int) -> None:
        self.monthly_credits = monthly_credits

        super().__init__(
            f"a monthly allowance of {monthly_credits:,} credits matches "
            f"no known plan; pass plan= to name the account's own",
        )


class LocalOnlyError(LibraryError):
    """An operation that requires API access on a local client.

    A missing record in a lookup by ID raises `NotFoundError` instead.

    Attributes
    ----------
    asked : `str`
        API path or name of the requested operation.
    """

    def __init__(self, asked: str) -> None:
        self.asked = asked

        super().__init__(f"a local client cannot reach the API: {asked}")


class UnsupportedLanguageError(LibraryError):
    """A language unavailable as a path segment for the requested game.

    Attributes
    ----------
    language : `str`
        String representation of the requested language.
    tcg : `str`
        Game's API path segment.
    supported : `tuple[str, ...]`
        Available language segments, empty for unsegmented paths.

    Notes
    -----
    ``docs/api-endpoints.md`` lists the games with language segments.
    """

    def __init__(
        self,
        tcg:       str,
        language:  Any,
        supported: tuple[str, ...],
    ) -> None:
        self.language  = str(language)
        self.tcg       = tcg
        self.supported = supported

        served = (
            "serves " + " and ".join(supported) if supported
            else "serves no language segment at all"
        )
        super().__init__(
            f"{tcg} does not serve {self.language}; it {served}",
        )


class UnsupportedResourceError(LibraryError):
    """An endpoint family unavailable for the requested game.

    Attributes
    ----------
    tcg : `str`
        Game's API path segment.
    resource : `str`
        Requested endpoint family, such as ``products``.
    """

    def __init__(self, tcg: str, resource: str) -> None:
        self.tcg      = tcg
        self.resource = resource
        super().__init__(f"{tcg} does not serve {resource}")


class QueryError(LibraryError):
    """A search query that cannot be built or evaluated locally.

    Attributes
    ----------
    field : `str` | `None`
        Dotted field path, or `None` for a query-wide error.
    value : `Any`
        Supplied field value, or `None` when omitted.
    reason : `str`
        Why the query failed.
    suggestions : `tuple[str, ...]`
        Similar field names, empty when there are no suggestions.

    Notes
    -----
    ``docs/queries.md`` describes query restrictions.
    """

    def __init__(
        self,
        reason:      str,
        *,
        field:       str | None = None,
        value:       Any = None,
        suggestions: Sequence[str] = (),
    ) -> None:
        self.field       = field
        self.value       = value
        self.reason      = reason
        self.suggestions = tuple(suggestions)

        where = f"{field}: " if field is not None else ""
        hint = (
            f" Did you mean {" or ".join(map(repr, self.suggestions))}?"
            if self.suggestions else ""
        )
        super().__init__(f"{where}{reason}{hint}")


# ── Storage ──────────────────────────────────────────────────────────────────

class StorageRequiredError(StorageError):
    """An operation requiring persistent storage when it is disabled.

    An in-memory database supports lookups but cannot retain a sync.

    Attributes
    ----------
    asked : `str`
        Name of the operation requiring persistence.
    """

    def __init__(self, asked: str) -> None:
        self.asked = asked

        super().__init__(
            f"{asked} needs a database to write to; set "
            f"storage.enabled in the configuration, or use the matching "
            f"get_ call",
        )


class StorageMigrationError(StorageError):
    """A database that could not be upgraded on open.

    Earlier migration steps remain committed.

    Attributes
    ----------
    at : `int`
        Schema generation when the upgrade stopped.
    target : `int`
        Schema generation required by this release.
    step : `Migration` | `None`
        Failed step, or `None` if the database schema is newer than the SDK.
    """

    def __init__(
        self, message: str, *,
        at:     int,
        target: int,
        step:   Migration | None = None,
    ) -> None:
        self.at     = at
        self.target = target
        self.step   = step

        super().__init__(message)


# ── Model Validation ─────────────────────────────────────────────────────────

class ModelValidationError(ModelError):
    """A payload that failed model validation.

    Unknown values of `scrydex.lib.ScrydexEnum` remain raw values.

    Attributes
    ----------
    model : `type[BaseModel]`
        Model class that rejected the payload.
    raw_data : `Any`
        Original input before validation.
    validation_error : `ValidationError`
        Original Pydantic exception with full field details.
    """

    def __init__(
        self,
        model:            type[BaseModel],
        raw_data:         Any,
        validation_error: ValidationError,
    ) -> None:
        self.model            = model
        self.raw_data         = raw_data
        self.validation_error = validation_error

        record = (
            f" {raw_data["id"]}"
            if isinstance(raw_data, dict) and "id" in raw_data
            else ""
        )
        detail = "\n".join(
            f"  {".".join(str(part) for part in error["loc"])}: "
            f"{error["msg"]} (got {clip(error["input"])})"
            for error in validation_error.errors(include_url=False)
        )

        super().__init__(
            f"{model.__name__}{record} could not validate the response "
            f"({validation_error.error_count()} error(s)):\n{detail}",
        )


def clip(value: Any, limit: int = 120) -> str:
    """Return the input's repr with an ellipsis if truncated.

    Parameters
    ----------
    limit : `int`
        Number of characters to keep before the ellipsis.
    """
    text = repr(value)
    return text if len(text) <= limit else f"{text[:limit]}..."


class WebhookSignatureError(WebhookError):
    """A missing, malformed, stale or mismatched webhook signature.

    Attributes
    ----------
    reason : `str`
        Failure description without the digest, secret or request body.
    """

    def __init__(self, reason: str) -> None:
        super().__init__(f"webhook signature rejected: {reason}")
        self.reason = reason


class ImageError(ScrydexException):
    """An invalid image URL or a failed image response.

    Image requests are unmetered. Transport failures propagate as
    `httpx` exceptions.

    Attributes
    ----------
    url : `str`
        Requested image URL.
    status_code : `int` | `None`
        HTTP status, including 200 for a non-image response, or `None`
        if the URL was rejected before sending the request.
    """

    def __init__(
        self,
        message:     str,
        *,
        url:         str,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.url         = url
        self.status_code = status_code
