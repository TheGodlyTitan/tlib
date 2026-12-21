from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar

from endpoint.errors import ConfigurationError
from endpoint.messages import PathTemplate
from endpoint.adapters import StdlibAdapter
from endpoint.codecs import DEFAULT_CODECS
from endpoint.runtime import Runtime

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any
    from endpoint.errors import ErrorRule
    from endpoint.adapters import ResponseAdapter
    from endpoint.auth import Auth
    from endpoint.cache import (
        AsyncCache,
        Cache,
    )
    from endpoint.codecs import Codec
    from endpoint.retry import RetryPolicy
    from endpoint.runtime import (
        ResponseObserver,
        RequestObserver,
    )


__all__ = (
    "BaseClient",
)


class BaseClient:
    """Shared configuration and lifetime for both client modes.

    Attributes
    ----------
    HOST : `ClassVar[str | None]`
        The scheme and host every request goes to, optionally with a
        path prefix. A subclass sets it, or the caller passes `host`.
    QUERY_PARAMS : `ClassVar[Mapping[str, str]]`
        Query parameters added to every request this client sends.
    HEADERS : `ClassVar[Mapping[str, str]]`
        Headers added to every request this client sends.
    ERRORS : `ClassVar[Mapping[int, ErrorRule]]`
        Status-to-exception overrides for every operation under this
        client. An API answering an authentication failure with 403
        rather than 401 is corrected once here, instead of on every
        namespace.
    CODECS : `ClassVar[Mapping[str, Codec]]`
        Codecs added to the framework's own, keyed by media type.
    MAX_REDIRECTS : `ClassVar[int]`
        Redirects to follow. Zero, the default, raises on a 3xx.
        Credentials are dropped at the first hop to another origin.
    IDEMPOTENCY_HEADER : `ClassVar[str | None]`
        The header this API reads an idempotency key from. Setting it
        sends a generated key with every POST and PATCH that names none,
        which makes them safe to retry.
    """

    HOST:         ClassVar[str | None]                    = None
    QUERY_PARAMS: ClassVar[Mapping[str, str]]             = {}
    HEADERS:      ClassVar[Mapping[str, str]]             = {}
    ADAPTER:      ClassVar[type[ResponseAdapter] | None]   = None
    ERRORS:       ClassVar[Mapping[int, ErrorRule]]        = {}
    CODECS:       ClassVar[Mapping[str, Codec]]            = {}

    MAX_REDIRECTS:      ClassVar[int]        = 0
    IDEMPOTENCY_HEADER: ClassVar[str | None] = None

    def __init__(
        self,
        host:        str | None                   = None,
        auth:        Auth | None                  = None,
        adapter:     ResponseAdapter | None       = None,
        transport:   Any                          = None,
        headers:     Mapping[str, str] | None     = None,
        params:      Mapping[str, str] | None     = None,
        timeout:     float | None                 = None,
        cache:       Cache | AsyncCache | None    = None,
        bound:       Mapping[str, object] | None  = None,
        on_response: ResponseObserver | None      = None,
        on_request:  RequestObserver | None       = None,
        retry:       RetryPolicy | None           = None,
        deadline:    float | None                 = None,
    ) -> None:
        resolved = host or type(self).HOST
        if not resolved:
            raise ConfigurationError(
                f"{type(self).__name__} has no host; set HOST on the class "
                f"or pass host= to the constructor",
            )

        chosen = transport if transport is not None else (
            self.default_transport()
        )
        defaults = {**type(self).QUERY_PARAMS, **(params or {})}

        self.host      = resolved.rstrip("/")
        self.closed    = False
        self.transport = self.check_transport(chosen)
        self.bound: dict[str, object] = dict(bound or {})

        self.runtime = Runtime(
            transport          = self.transport,
            base_url           = self.host,
            adapter            = adapter or self.default_adapter(),
            auth               = auth,
            headers            = {**type(self).HEADERS, **(headers or {})},
            query_params       = tuple(defaults.items()),
            timeout            = timeout,
            cache              = self.check_cache(cache),
            on_response        = on_response,
            on_request         = on_request,
            errors             = self.error_map(),
            retry              = retry,
            deadline           = deadline,
            codecs             = {**DEFAULT_CODECS, **type(self).CODECS},
            max_redirects      = type(self).MAX_REDIRECTS,
            idempotency_header = type(self).IDEMPOTENCY_HEADER,
        )

    # ── Subclass Hooks ───────────────────────────────────────────────────────

    def default_adapter(self) -> ResponseAdapter:
        """Return the adapter to use when the caller supplied none.

        Instantiates `ADAPTER` where a subclass declares one, so an SDK
        names its model library once on the class rather than at every
        call site. Falls back to `StdlibAdapter`, which builds what the
        standard library can and depends on nothing.
        """
        declared = type(self).ADAPTER
        if declared is not None:
            return declared()
        return StdlibAdapter()

    def error_map(self) -> dict[int, ErrorRule]:
        """Return this client's status overrides, merged down the MRO.

        A subclass's `ERRORS` wins over the class it inherited from, so
        one client may extend another's map rather than replacing it.
        """
        merged: dict[int, ErrorRule] = {}
        for klass in reversed(type(self).__mro__):
            declared = klass.__dict__.get("ERRORS")
            if declared:
                merged.update(declared)
        return merged

    def default_transport(self) -> Any:
        """Return the transport to use when the caller supplied none.

        Override to change the default for one SDK.
        """
        raise NotImplementedError

    def check_transport(self, transport: Any) -> Any:
        """Return `transport` if it matches this client's execution mode.

        Override is not expected; each mode supplies its own.
        """
        raise NotImplementedError

    def check_cache(
        self,
        cache: Cache | AsyncCache | None,
    ) -> Cache | AsyncCache | None:
        """Return `cache` if this client's execution mode can use it."""
        return cache

    # ── Runtime ──────────────────────────────────────────────────────────────

    def require_runtime(self) -> Runtime:
        """Return this client's runtime.

        Raises
        ------
        `ConfigurationError`
            If the client has been closed, since its transport can no
            longer send.
        """
        if self.closed:
            raise ConfigurationError(
                f"{type(self).__name__} is closed; build a new client rather "
                f"than reusing a closed one",
            )
        return self.runtime

    def url_for(self, path: str, values: Mapping[str, object]) -> str:
        """Return the absolute URL of one path, or of a URL as given."""
        runtime = self.require_runtime()
        if path.startswith(("http://", "https://")):
            return path
        full = PathTemplate.parse(path)
        return runtime.url_for(full.render({**self.bound, **values}))

    def __repr__(self) -> str:
        state = "closed" if self.closed else "open"
        return f"<{type(self).__name__} {self.host} {state}>"
