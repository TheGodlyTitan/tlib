"""Endpoint -- reusable infrastructure for hand-written API clients.

Declare an API's shape and Endpoint builds the request, sends it, and
hands back the response. It is API-agnostic and model-agnostic: nothing
here knows which API it is talking to, and nothing requires an SDK's
models to inherit from it.

Everything a caller needs is importable from this module. Picking an
execution mode decides which half to import:

| Blocking      | Awaited            |
|---------------|--------------------|
| `Client`      | `AsyncClient`      |
| `Namespace`   | `AsyncNamespace`   |
| `Resource`    | `AsyncResource`    |
| `@operation`  | `@async_operation` |

`@namespace` and `@resource` serve both.

Examples
--------
.. code-block:: python

    from endpoint import AsyncClient, AsyncNamespace, async_operation
    from endpoint import namespace, OpMethod

    class Servers(AsyncNamespace[dict]):
        PATH = "/servers"

        @async_operation(OpMethod.GET, "/{server_id}")
        def retrieve(self, server_id: str) -> dict: ...

    class Minecraft(AsyncClient):
        HOST = "https://api.minecraft.com/v1"

        @namespace()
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
from .params import (
    QueryStyle,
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
from .retry import (
    RetryBudget,
    RetryPolicy,
)
from .ratelimit import (
    RateLimitTracker,
    integer_header,
    RateLimit,
)
from .pagination import (
    paginate_async,
    paginate,
)
from .components import (
    AsyncNamespace,
    AsyncResource,
    Namespace,
    Resource,
)
from .operations import (
    AsyncDeclarator,
    async_operation,
    AsyncOperation,
    Operation,
    namespace,
    operation,
    resource,
    Mount,
)
from .request import (
    RequestOptions,
    OpMethod,
    Request,
)
from .paths import PathTemplate
from .runtime import (
    ResponseObserver,
    RequestObserver,
    Runtime,
)
from .client import (
    AsyncClient,
    Client,
)
from .response import (
    Response,
    Result,
)
from .streaming import (
    AsyncStream,
    Stream,
)
from .transport import (
    AsyncHTTPXTransport,
    AsyncTransport,
    HTTPXTransport,
    SyncTransport,
)


__all__ = (
    # Clients
    "AsyncClient",
    "Client",

    # Components
    "AsyncNamespace",
    "AsyncResource",
    "Namespace",
    "Resource",

    # Declaration
    "async_operation",
    "namespace",
    "operation",
    "resource",
    "AsyncDeclarator",
    "AsyncOperation",
    "OpMethod",
    "Operation",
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
    "RequestObserver",
    "RateLimitTracker",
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

    # Codecs
    "FORM_MEDIA",
    "FormCodec",
    "CSVCodec",
    "XMLCodec",
    "Codec",

    # Authentication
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
