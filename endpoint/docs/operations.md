# Operations

An operation is one API call, declared as an ordinary Python signature.
The decorated function's body never runs: its signature says what a
caller passes, its return annotation says what comes back.

```python
class Servers(Resource[Server]):
    PATH = "/servers"

    @operation.get("/{server_id}")
    def retrieve(self, server_id: str) -> Server: ...
```

## Declaring one

`operation` has a method each for `get`, `post`, `put`, `patch` and
`delete`. Any other method goes first in the general form, as `HTTPMethod`
or a plain string:

```python
@operation.get("/{server_id}")
@operation(HTTPMethod.HEAD, "/{server_id}")
@operation("PURGE", "/cache")
```

Both forms take the same arguments and give the same operation:

| Argument | Meaning |
|---|---|
| `path` | Path relative to the component's. Defaults to `/` |
| `response` | Response model, where it differs from the return annotation |
| `unwrap` | A function opening the envelope `response` names. See [Envelopes](#envelopes-stay-the-sdks-business) |
| `formats` | Other representations a caller may ask for with `.using(...)`. See [Formats](guides/models.md#formats) |
| `status` | The single status treated as success. `None` accepts any 2xx |
| `errors` | Status-to-exception overrides for this operation alone |
| `auth` | Whether to send credentials. `None` inherits the component's `AUTH` |
| `media_type` | The response format to ask for and require. Sent as `Accept`; a body or stream labelled otherwise raises `ResponseDecodingError` |
| `headers` | Headers this operation always sends, such as `Prefer`. An argument of the same name replaces one |
| `retry` | Whether a retry policy may repeat the call. `None` allows it for idempotent methods. See [Reliability](guides/reliability.md) |
| `next_page` | What follows a page, for `.pages(...)` and `.items(...)`. See [Pagination](guides/pagination.md) |
| `page_limit` | Pages a walk may yield before it raises `PaginationError`. Defaults to 1,000 |

The method decides whether a call may be retried without an idempotency
key: `POST` and `PATCH` may not. Nothing else is assumed from it, so a
`GET` may carry a body.

The component decides whether a call blocks or is awaited. On an
`AsyncResource` a declaration may be written `def` or `async def`; on a
blocking component it is always `def`.

## Where each argument goes

Two rules, and the explicit one always wins.

**1. A marker decides.** `Annotated[T, Query()]`, and likewise `Path`,
`Header` and `Body`.

**2. Otherwise it is inferred:**

| The parameter | Becomes |
|---|---|
| Matches a `{placeholder}` in the resolved path | A path parameter |
| Is named `body` | The request body |
| Anything else | A query parameter |

Inference is the convenience; a marker is the contract. Write markers in
an SDK others will read, so nobody has to know the inference rules.

The resolved path is the component's mount path joined with the
operation's, so a parameter filling a parent's placeholder is recognised:

```python
class Worlds(Resource[World]):
    PATH = "/{server_id}/worlds"

    @operation.get("/{world_id}")
    def retrieve(self, server_id: str, world_id: str) -> World: ...
    #            ^ from PATH          ^ from the operation path
```

This is why the binding plan is built on first use rather than at
decoration time: a mount path is not known while the class is still being
defined.

The first parameter stands for the component, whatever its name. A
keyword-only parameter is not taken by position. An annotation must be
importable at run time: one named only under `TYPE_CHECKING` raises
`DefinitionError`.

## Markers

```python
from typing import Annotated
from endpoint import Query, Path, Header, Body, QueryStyle
```

| Marker | Argument | Notes |
|---|---|---|
| `Path(alias=...)` | A path placeholder | Must name a placeholder the path declares, or `DefinitionError` |
| `Query(alias=..., style=..., send_none=..., spread=...)` | A query parameter | `None` is omitted unless `send_none`. `spread` sends each field of a model or mapping as its own parameter |
| `Header(alias=...)` | A request header | Underscores become hyphens: `if_match` sends `if-match` |
| `Body(media_type=...)` | The request body | JSON by default; any type with a codec, such as `FORM_MEDIA`; `multipart/form-data` sends files and fields |

`Path`, `Query` and `Header` also take `encoder=`, a function from a value
to its text, for an API that reads it differently. `Query` calls it once for
each item of a list and each value of a mapping; `Path` and `Header` pass it
the whole value:

```python
latitude: Annotated[float, Query(encoder=lambda v: f"{v:.4f}")]
```

The encoder also applies to a value given by `bind`, a mount or `bound=`.

A marker may sit inside a union with `None` or a `type` alias. Two
parameters may not share one wire name.

Text, numbers, dates, enum members and any class with its own `__str__` can
be sent. `None` inside a collection, `bytes`, or a collection where one value
belongs raises `RequestValidationError` naming the argument.

In a multipart body, `bytes`, files open in binary mode and
`(name, content)` tuples are files. Scalars are plain fields, `None` is left
out, and a list repeats its name. The `Content-Type` is written for you, with
the boundary between the parts; one you set is used only if it is
`multipart/form-data` and names a boundary. A body no codec writes must be
passed as `bytes`, an open file or an iterator of `bytes`.

An open binary file as the whole body is sent as it is under any other type, with
its length and without loading it. An iterator is too where no codec writes the
type, in chunks of unknown length:

```python
@operation.put("/imports/{import_id}/data")
def upload(
    self,
    import_id: str,
    body:      Annotated[BinaryIO, Body(media_type="application/x-ndjson")],
) -> Import: ...
```

An `AsyncClient` also takes an async iterator. It reads a file on the event loop,
64 KB at a time. Neither a file nor an iterator is sent a second time.

A model in a multipart body is read as its adapter writes it to JSON, so its
`bytes` fields are not files. Pass a mapping to upload one.

### Per-call options

An operation that declares `options: RequestOptions | None = None` lets a
caller set a timeout, deadline, idempotency key, headers or query parameters for
one call. The parameter is recognised by its type.

### Query styles

APIs disagree about collections, and the difference is not cosmetic: an
API expecting `?id=1,2` reads `?id=1&id=2` as a single value of `1`.

| `QueryStyle` | `[1, 2]` becomes |
|---|---|
| `REPEAT` (default) | `?id=1&id=2` |
| `COMMA` | `?id=1,2` |
| `SPACE` | `?id=1%202` |
| `BRACKET` | `?id[]=1&id[]=2` |
| `INDEXED` | `?id[0]=1&id[1]=2` |

An empty collection emits nothing, since no API reads an empty repeat as a
value. Booleans render `true` and `false`, enum members as their value,
and dates in ISO 8601. A mapping renders as `name[key]=value`, and a
collection inside it as `name[key][0]=value` whatever the style.

## Response models

Resolved most specific first:

1. An explicit `response=` on the operation.
2. The declaration's return annotation.
3. The component's `MODEL`.

An operation with none of the three raises `DefinitionError` on its first
call. `-> None` means there is no body to return. A type parameter of the
component stands for the model its class was given; see
[A shared base](guides/components.md#a-shared-base).

These annotations are handled by the framework rather than the adapter:

| Return annotation | Result |
|---|---|
| `None` | `None`, for a 204 and anything else with no body |
| `bytes` | The raw body |
| `str` | The decoded text |
| `Response` | The response object itself, headers included |
| `Result[Model]` | The decoded model as `value`, and its `response` |
| `Stream`, `AsyncStream` | The body unread, to iterate and close |

Anything else goes to the client's adapter, through a codec where the
body is not JSON. The default adapter builds dataclasses and `TypedDict` types; see
[Models and formats](guides/models.md). An empty body returns `None`
whatever the declared model.

### Envelopes stay the SDK's business

An API returning `{"bills": [...], "pagination": {...}}` is declared by
annotating the envelope, not the item:

```python
@operation.get("/")
def list(self, limit: int = 20) -> BillPage: ...   # not list[Bill]
```

Endpoint imposes no envelope shape. A generic `Page[T]` declared by the SDK
covers every listing it has.

Where the envelope holds one record and nothing a caller wants, name it with
`response=` and open it with `unwrap=`. The annotation is what comes out:

```python
@operation.get(
    "/{card_id}",
    response = Record[Card],            # {"data": {...}}
    unwrap   = attrgetter("data"),
)
def retrieve(self, card_id: str) -> Card: ...
```

`unwrap` receives whatever `response=` names, so with `Result[Record[Card]]`
it can read a header too. `next_page` still receives the whole envelope. An
empty body returns `None` without calling it. If it fails, the call raises
`ResponseValidationError`; an Endpoint exception it raises itself is kept.
A type checker cannot compare its result with the annotation.

## Errors

Resolution runs most specific first: the operation's own `errors`, the
nearest component's `ERRORS`, its parents', the client's, then the
framework defaults.

```python
class Servers(Resource[Server]):
    ERRORS = {404: ServerNotFoundError}          # this and everything below

    @operation.post(
        
        "/{server_id}/start",
        status = 202,
        errors = {409: ServerConflictError},     # this operation only
    )
    def start(self, server_id: str) -> ServerJob: ...
```

An SDK exception extends the framework's, so a caller who has never heard
of the API can still catch it:

```python
class ServerNotFoundError(NotFoundError): ...
```

[Errors](guides/errors.md) holds the hierarchy, and shows how one status
can select between exceptions.

## Failing before the network

Anything checkable without a request is checked without one, because a
rejected request still costs quota at some APIs and a silently
mis-encoded one costs more.

| Raised | When |
|---|---|
| `DefinitionError` | At class definition: a malformed path, a mode mismatch, a `Path` marker naming no placeholder, two bodies, `*args`. Also an operation on a client, or a name Endpoint uses itself, such as `bind` or `host` |
| `DefinitionError` | At first use: an annotation that cannot be resolved, two parameters with one wire name, a mount fixing a value already bound to another |
| `RequestValidationError` | At call time, before sending: a missing required argument, an unknown keyword, one argument supplied twice, an unfilled placeholder, a path value that is empty, `.` or `..`, or has such a part next to a slash or backslash, or before a trailing space, `;`, `?` or `#` |

```python
await client.servers.worlds.retrieve("srv_001")
# RequestValidationError: Worlds.retrieve: missing required argument(s): world_id
# -- and transport.calls is still empty
```

## Imperative calls

`client.request(method, path, model, ...)` sends a call nothing declares,
and a component's own `request` does the same beneath its path. Both get
the client's retries, errors and codecs. A complete URL is sent to where it
points, with its placeholders filled like any other path. A query or
fragment is sent as written; a relative path with a placeholder there is
refused, so pass the value in `params=`.

## Operations with logic

A declaration covers the ordinary case. Where an operation needs real
logic -- reading one resource to decide whether to act on another -- write
an ordinary method and call the declared operations from it:

```python
class Servers(AsyncResource[Server]):
    @operation.get("/{server_id}")
    def retrieve(self, server_id: str) -> Server: ...

    @operation.post("/{server_id}/restart", status=202)
    def restart(self, server_id: str) -> ServerJob: ...

    async def restart_if_online(self, server_id: str) -> ServerJob | None:
        server = await self.retrieve(server_id)
        if server.status is not ServerStatus.ONLINE:
            return None
        return await self.restart(server_id)
```

The method is plain Python with no framework involvement, which is the
point of keeping declarations inert.
