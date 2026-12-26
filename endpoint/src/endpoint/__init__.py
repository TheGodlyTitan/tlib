"""Endpoint -- reusable infrastructure for hand-written API clients.

Declare an API's shape and Endpoint builds the request, sends it, and
hands back the response. It is API-agnostic and model-agnostic: nothing
here knows which API it is talking to, and nothing requires an SDK's
models to inherit from it.

Everything a caller needs is importable from this module. Picking an
execution mode decides which half to import:

| Blocking   | Awaited         |
|------------|-----------------|
| `Client`   | `AsyncClient`   |
| `Resource` | `AsyncResource` |

`@operation` and `@mount` serve both.

Examples
--------
.. code-block:: python

    from endpoint import AsyncClient, AsyncResource
    from endpoint import mount, operation

    class Servers(AsyncResource[dict]):
        PATH = "/servers"

        @operation.get("/{server_id}")
        def retrieve(self, server_id: str) -> dict: ...

    class Minecraft(AsyncClient):
        HOST = "https://api.minecraft.com/v1"

        @mount()
        def servers(self) -> Servers: ...
"""
from __future__ import annotations

from .errors import (
    UnprocessableEntityError,
    ResponseValidationError,
    RequestValidationError,
    DeadlineExceededError,
    ResponseDecodingError,
    EndpointTimeoutError,
    RequestEncodingError,
    AuthenticationError,
    InternalServerError,
    ConfigurationError,
    NotModifiedError,
    BadRequestError,
    DefinitionError,
    HTTPStatusError,
    PaginationError,
    ForbiddenError,
    RateLimitError,
    TransportError,
    ConflictError,
    EndpointError,
    NotFoundError,
    ResponseError,
    RequestError,
    ErrorRule,
)
from .messages import (
    RequestOptions,
    PathTemplate,
    AsyncStream,
    QueryStyle,
    HTTPMethod,
    Response,
    Request,
    Result,
    Stream,
)
from .params import (
    Location,
    Header,
    Param,
    Query,
    Body,
    Path,
)
from .adapters import (
    AdapterRegistry,
    PydanticAdapter,
    ResponseAdapter,
    ModelConverter,
    MsgspecAdapter,
    StdlibAdapter,
    DictAdapter,
)
from .auth import (
    RenewableAuth,
    ExpiringAuth,
    ApiKeyAuth,
    BearerAuth,
    BasicAuth,
    NoAuth,
    Auth,
)
from .cache import (
    MemoryCache,
    SQLiteCache,
    AsyncCache,
    Cache,
)
from .codecs import (
    FORM_MEDIA,
    FormCodec,
    CSVCodec,
    XMLCodec,
    Codec,
)
from .transports import (
    AsyncHTTPXTransport,
    AsyncTransport,
    HTTPXTransport,
    SyncTransport,
)
from .retry import (
    RetryBudget,
    RetryPolicy,
)
from .ratelimit import (
    RateLimitTracker,
    RateLimitReset,
    integer_header,
    RateLimit,
)
from .pagination import (
    paginate_async,
    paginate,
)
from .binding import type_argument
from .engine import (
    ResponseObserver,
    AttemptObserver,
    RequestObserver,
    AttemptEvent,
    CallContext,
    BeforeSend,
    Runtime,
)
from .clients import (
    ClientOptions,
    AsyncClient,
    Client,
)
from .components import (
    AsyncResource,
    Resource,
)
from .mounts import (
    mount,
    Mount,
)
from .operations import (
    AsyncPagedCall,
    Declarator,
    Operation,
    operation,
    PagedCall,
    Format,
)


__all__ = (
    # Clients
    "ClientOptions",
    "AsyncClient",
    "Client",

    # Components
    "AsyncResource",
    "Resource",

    # Declaration
    "operation",
    "mount",
    "AsyncPagedCall",
    "Declarator",
    "HTTPMethod",
    "Operation",
    "PagedCall",
    "Format",
    "Mount",

    # Parameters
    "QueryStyle",
    "Location",
    "Header",
    "Query",
    "Param",
    "Path",
    "Body",

    # Messages
    "PathTemplate",
    "RequestOptions",
    "Response",
    "Request",
    "Runtime",
    "Result",

    # Streaming
    "AsyncStream",
    "Stream",

    # Execution
    "ResponseObserver",
    "AttemptObserver",
    "RequestObserver",
    "AttemptEvent",
    "CallContext",
    "BeforeSend",
    "RateLimitTracker",
    "RateLimitReset",
    "integer_header",
    "RetryBudget",
    "RetryPolicy",
    "RateLimit",

    # Pagination
    "paginate_async",
    "paginate",

    # Transports
    "AsyncHTTPXTransport",
    "HTTPXTransport",
    "AsyncTransport",
    "SyncTransport",

    # Adapters
    "ResponseAdapter",
    "AdapterRegistry",
    "PydanticAdapter",
    "MsgspecAdapter",
    "ModelConverter",
    "StdlibAdapter",
    "DictAdapter",
    "type_argument",

    # Codecs
    "FORM_MEDIA",
    "FormCodec",
    "CSVCodec",
    "XMLCodec",
    "Codec",

    # Authentication
    "RenewableAuth",
    "ExpiringAuth",
    "ApiKeyAuth",
    "BearerAuth",
    "BasicAuth",
    "NoAuth",
    "Auth",

    # Caching
    "MemoryCache",
    "SQLiteCache",
    "AsyncCache",
    "Cache",

    # Errors
    "UnprocessableEntityError",
    "ResponseValidationError",
    "RequestValidationError",
    "ResponseDecodingError",
    "RequestEncodingError",
    "EndpointTimeoutError",
    "DeadlineExceededError",
    "AuthenticationError",
    "InternalServerError",
    "ConfigurationError",
    "HTTPStatusError",
    "NotModifiedError",
    "DefinitionError",
    "PaginationError",
    "BadRequestError",
    "RateLimitError",
    "TransportError",
    "ForbiddenError",
    "ResponseError",
    "EndpointError",
    "ConflictError",
    "NotFoundError",
    "RequestError",
    "ErrorRule",
)

__version__ = "0.1.0"
