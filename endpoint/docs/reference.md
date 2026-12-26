# API reference

Every public name and what it is for. The docstring on each one holds its
parameters, errors and examples: `python -m pydoc endpoint.RetryPolicy`.

## Clients

| Name | Purpose |
|---|---|
| `AsyncClient` | A client whose operations are awaited. |
| `Client` | A client whose operations block until their response arrives. |
| `ClientOptions` | The settings a client subclass's constructor passes on. |

## Components and operations

| Name | Purpose |
|---|---|
| `AsyncPagedCall` | Types an operation read from an async component. |
| `AsyncResource` | An awaited component, mounted on a client or another component. |
| `Declarator` | Types the decorator `operation` returns. |
| `Format` | One more representation an operation answers in, and its model. |
| `Mount` | One child component declared on a client or another component. |
| `mount` | Mount a component on a client or another component, at `path`. |
| `operation` | Declare one API call on a component, by any method or with `.get`, `.post`, `.put`, `.patch` or `.delete`. |
| `Operation` | One declared API call, run in the mode of the component it is on. |
| `PagedCall` | Types an operation read from a blocking component. |
| `Resource` | A blocking component, mounted on a client or another component. |

## Requests and parameters

| Name | Purpose |
|---|---|
| `Body` | Marks an argument as the request body. |
| `Header` | Marks an argument as a request header. |
| `HTTPMethod` | The HTTP method of a request. |
| `Location` | Where in a request one argument is placed. |
| `Param` | Base marker describing where one argument goes and under what name. |
| `Path` | Marks an argument as filling a `{placeholder}` in the path. |
| `PathTemplate` | One path with zero or more `{name}` placeholders in it. |
| `Query` | Marks an argument as a query-string parameter. |
| `QueryStyle` | How a collection-valued query parameter is serialised. |
| `Request` | One fully resolved HTTP request, ready for a transport. |
| `RequestOptions` | Per-call settings an operation accepts by declaring a parameter. |

## Responses

| Name | Purpose |
|---|---|
| `AsyncStream` | A response body read in chunks, awaiting each one. |
| `Response` | One HTTP response, with its body held as bytes. |
| `Result` | A decoded value together with the response that carried it. |
| `Stream` | A response body read in chunks, blocking for each one. |

## Models and formats

| Name | Purpose |
|---|---|
| `AdapterRegistry` | Picks an adapter per type, so one client can mix model libraries. |
| `Codec` | Converts between body bytes and plain Python values. |
| `CSVCodec` | Reads a headed CSV document into one mapping per row. |
| `DictAdapter` | Returns parsed JSON and ignores any declared response model. |
| `FORM_MEDIA` | The media type of a form-encoded body. |
| `FormCodec` | Reads and writes `application/x-www-form-urlencoded`. |
| `ModelConverter` | Builds a model from plain values some codec already decoded. |
| `MsgspecAdapter` | Decodes responses into `msgspec.Struct` types and plain types. |
| `PydanticAdapter` | Validates responses into Pydantic v2 models. |
| `ResponseAdapter` | Converts between JSON bytes and an SDK's own types. |
| `StdlibAdapter` | Builds dataclasses, `TypedDict` types and native containers. |
| `type_argument` | Return what fills a generic class's type parameter for one value. |
| `XMLCodec` | Reads XML into nested mappings. |

## Authentication

| Name | Purpose |
|---|---|
| `ApiKeyAuth` | Sends an API key in a header or as a query parameter. |
| `Auth` | Applies credentials to a request. |
| `BasicAuth` | Sends a username and password as HTTP basic authentication. |
| `BearerAuth` | Sends a token as `Authorization: Bearer <token>`. |
| `ExpiringAuth` | Credentials that know when to be renewed before the API refuses them. |
| `RenewableAuth` | Credentials that can be renewed when the API refuses them. |
| `NoAuth` | Applies nothing, for a client that needs no credential. An operation or component turns credentials off with `auth=False` or `AUTH = False`. |

## Reliability

| Name | Purpose |
|---|---|
| `AsyncCache` | The awaited twin of `Cache`, for a store reached over a socket. |
| `AttemptEvent` | How one request that was sent ended. |
| `AttemptObserver` | A function called with how each request ended, failures included. |
| `BeforeSend` | A function that may wait before each request is sent. |
| `CallContext` | Which call one request belongs to. |
| `Cache` | Stores response bytes against a key, blocking on each call. |
| `integer_header` | Return one header as an integer, or `None` if absent or not a number. |
| `MemoryCache` | Holds entries in a dictionary for the life of the process. |
| `paginate` | Yield `first` and every page after it. |
| `paginate_async` | Yield `first` and every page after it, awaiting `fetch`. |
| `RateLimit` | One reading of an API's allowance, taken from one response. |
| `RateLimitReset` | Reads how long until a spent allowance resets, from two headers. |
| `RateLimitTracker` | Keeps the latest allowance reading, and counts responses. |
| `RequestObserver` | A function called with every request before it is sent. |
| `ResponseObserver` | A function called with every response before it is judged. |
| `RetryBudget` | Limits retries across every call sharing it. |
| `RetryPolicy` | How often to repeat a failed attempt, and how long to wait. |
| `Runtime` | Everything a mounted declaration needs to execute one call. |
| `SQLiteCache` | Holds entries in a SQLite table that survives a restart. |

## Transports

| Name | Purpose |
|---|---|
| `AsyncHTTPXTransport` | Sends requests through an `httpx2.AsyncClient`. |
| `AsyncTransport` | Sends a request and awaits the response. |
| `HTTPXTransport` | Sends requests through a blocking `httpx2.Client`. |
| `SyncTransport` | Sends a request and blocks until the response arrives. |

## Errors

| Name | Purpose |
|---|---|
| `AuthenticationError` | HTTP 401. Credentials are missing, expired or invalid. |
| `BadRequestError` | HTTP 400. The API rejected the request as malformed. |
| `ConfigurationError` | A client is configured in a way that cannot serve a request. |
| `ConflictError` | HTTP 409. The request conflicts with the resource's current state. |
| `DeadlineExceededError` | A whole operation exceeded its deadline, retries included. |
| `DefinitionError` | An API declaration is malformed. |
| `EndpointError` | Base class for every error this framework raises. |
| `EndpointTimeoutError` | A single network call exceeded its timeout. |
| `ErrorRule` | An exception class, or a function choosing one from a response. |
| `ForbiddenError` | HTTP 403. The credentials are valid but lack permission. |
| `HTTPStatusError` | The API returned a status the operation does not accept. |
| `InternalServerError` | HTTP 5xx. The API failed to handle a request it accepted. |
| `NotFoundError` | HTTP 404. No resource exists at the requested path. |
| `NotModifiedError` | HTTP 304. The cached copy the request validated is still current. |
| `PaginationError` | A paginated traversal could not continue. |
| `RateLimitError` | HTTP 429. The client exceeded the API's rate limit. |
| `RequestEncodingError` | A request body could not be encoded. |
| `RequestError` | A request could not be built, or the client refused to send it. |
| `RequestValidationError` | Supplied arguments do not satisfy an operation's declaration. |
| `ResponseDecodingError` | A response body was not valid for its declared media type. |
| `ResponseError` | A response arrived but could not be turned into a result. |
| `ResponseValidationError` | A decoded body did not satisfy the operation's response model. |
| `TransportError` | The network call failed before the whole response arrived. |
| `UnprocessableEntityError` | HTTP 422. The request parsed but failed the API's validation. |

## `endpoint.testing`

| Name | Purpose |
|---|---|
| `AsyncMockTransport` | Answers an async client's requests from routes. |
| `check_operations` | Raise for the first operation whose declaration is broken. |
| `chunk_body` | Return `content` cut into pieces of `CHUNK_SIZE`. |
| `from_manifest` | Return a transport serving every operation a manifest indexes. |
| `list_operations` | Return every operation reachable from a client or its class. |
| `MockRouter` | Routes requests to canned answers and records each one. |
| `MockTransport` | Answers a blocking client's requests from routes. |
| `OperationInfo` | One operation a client declares, and where it is reached. |
| `RecordedCall` | One request a mock transport was asked to send. |
| `Route` | One canned answer, matched by method and exact path. |
| `uncalled_operations` | Return the operations none of these clients has called. |
