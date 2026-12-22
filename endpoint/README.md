# Endpoint

Reusable infrastructure for **hand-written** Python API clients. Declare an
API's shape and Endpoint builds the request, sends it, and hands back the
response.

> Status: pre-alpha. The public surface is not stable. See
> [the issue log](development/issues.md) for what is missing or deferred.

```python
from typing import Annotated
from endpoint import AsyncClient, AsyncNamespace, async_operation
from endpoint import BearerAuth, namespace, OpMethod, Query

class Servers(AsyncNamespace[Server]):
    PATH   = "/servers"
    ERRORS = {404: ServerNotFoundError}

    @async_operation(OpMethod.GET, "/", auth=False)
    def list(self, limit: Annotated[int, Query()] = 20) -> Page[Server]: ...

    @async_operation(OpMethod.GET, "/{server_id}")
    def retrieve(self, server_id: str) -> Server: ...

class Minecraft(AsyncClient):
    HOST    = "https://api.minecraft.com/v1"
    ADAPTER = PydanticAdapter

    @namespace()
    def servers(self) -> Servers: ...


async with Minecraft(auth=BearerAuth(token)) as mc:
    page   = await mc.servers.list(limit=20)   # -> Page[Server]
    server = await mc.servers.retrieve("srv_001")
```

The method bodies never run. Their signatures say what a caller passes,
their return annotations say what comes back, and both are read once when
the operation is first used.

## When to use something else

| Instead | When |
|---|---|
| Raw `httpx2` | A handful of endpoints. Endpoint earns nothing below that |
| `openapi-python-client`, Stainless, Speakeasy | The API publishes a usable OpenAPI spec. Generate it |
| `hishel` | You want RFC 9111 HTTP caching |

Endpoint's niche is narrow and worth stating plainly: **APIs with no
usable spec, enough nesting that hand-rolled path building gets tedious,
and an SDK you want to keep authoring yourself.**

## What it gives you

- **Declarative structure** — client, namespace, resource, operation, with
  resources nesting arbitrarily and inheriting their parent's path
  parameters.
- **Static types that survive it** — `mc.servers.worlds.bind(server_id="x")
  .retrieve("x", "y")` resolves to `World` under mypy *and* pyright, with
  no `# type: ignore` in SDK code.
- **Both execution modes** — blocking and awaited, each first-class.
- **Model-agnostic** — pydantic, msgspec, dataclasses, `TypedDict` or
  plain dicts, mixed in one client if you like.
- **Format-agnostic** — JSON, XML, CSV, forms, multipart and streams.
- **Explicit reliability** — retries, deadlines, idempotency keys,
  redirects and revalidation. All off until asked for, and a mutation is
  never repeated without a key.
- **Fails before the network** — a missing argument, an unknown keyword or
  an unfilled path placeholder raises before a request is sent.
- **A mock transport** — fixture-driven, request-recording, and able to
  script failures.

One runtime dependency: `httpx2`.

## Install

Not published. From a clone of the workspace:

```bash
pip install -e "./endpoint[pydantic]"
```

Then read [Getting started](docs/getting-started.md).

## Layout

```text
endpoint/
├── src/endpoint/   → the framework
├── examples/       → API clients, each with a spec and a retrospective
├── tests/          → deterministic tests; HTTP ones use a loopback server
├── docs/           → guides, architecture and API reference
├── development/    → roadmap, progress, backlog, issues and proposals
└── typecheck.py    → type assertions, read by mypy and pyright
```

## The pieces

```text
Client ──────────── host, credentials, transport, adapter, lifetime
  └── Namespace ──── mounted on a client; owns a path from the host root
        ├── Operation ── one API call
        └── Resource ─── mounted on a namespace or resource
              └── Operation
```

**Namespace or resource?** Can it be reached directly from the client,
without going through another component? Yes gives a namespace, no gives a
resource. Nothing else differs, and `@namespace`/`@resource` raise
`DefinitionError` at class-definition time if mounted in the wrong place —
so the rule never becomes a question.

### Modes

| Blocking | Awaited |
|---|---|
| `Client` | `AsyncClient` |
| `Namespace` | `AsyncNamespace` |
| `Resource` | `AsyncResource` |
| `@operation` | `@async_operation` |

`@namespace` and `@resource` serve both. An SDK serving both modes
declares its components twice, or generates the second tree with
`python -m endpoint.twin`. [Execution modes](docs/execution.md) explains
why Python's type system makes that unavoidable.

## Examples

| Example | Models | What it shows |
|---|---|---|
| [minecraft](examples/minecraft/) | Pydantic | Fictional API: nesting, cursor pages, uploads, downloads |
| [jsonplaceholder](examples/jsonplaceholder/) | dataclasses | CRUD, imperative calls |
| [pokemon](examples/pokemon/) | dataclasses, `TypedDict` | Linked entities, mixed model libraries |
| [congress](examples/congress/) | Pydantic | Fixed and bound mounts, offset and link pages |
| [github](examples/github/) | Pydantic | Both modes, `Link` pages, rate limits, uploads, redirects |
| [open_meteo](examples/open_meteo/) | Pydantic | Structured queries, encoders, two hosts |
| [nws](examples/nws/) | `TypedDict` | GeoJSON, JSON-LD and Atom from one API |
| [fred](examples/fred/) | msgspec | One model over JSON and XML, CSV, streams |
| [stripe](examples/stripe/) | msgspec | Forms, idempotency, retries, structured errors |
| [httpbin](examples/httpbin/) | native, `TypedDict` | Every HTTP behaviour, over real sockets |
| [scrydex](examples/scrydex/) | Pydantic | A sketch of the Scrydex SDK on Endpoint |

## Verification

From `endpoint/`, with `pip install -e ".[dev]"` and `pyright`:

```bash
pytest                                    # no internet required
mypy                                      # framework strict, and examples
pyright
ruff check src tests examples
```

`typecheck.py` is not a test module. It holds `reveal_type` assertions that
only a type checker can verify. pyright must see the interpreter that has
`pydantic` and `msgspec` installed (`--pythonpath`).

## Documentation

| Document | Covers |
|---|---|
| [Getting started](docs/getting-started.md) | A first client and its test |
| [Architecture](docs/architecture.md) | Responsibilities, precedence, limitations |
| [Clients](docs/guides/clients.md) | Settings, lifetime, undeclared calls |
| [Namespaces and resources](docs/guides/components.md) | Mounting, binding, inheritance |
| [Operations](docs/operations.md) | Parameters, bodies, responses |
| [Models and formats](docs/guides/models.md) | Adapters, codecs, streams |
| [Authentication](docs/guides/authentication.md) | Schemes and what is guaranteed |
| [Pagination](docs/guides/pagination.md) | Cursor, offset and link walks |
| [Errors](docs/guides/errors.md) | The hierarchy and custom exceptions |
| [Reliability](docs/guides/reliability.md) | Retries, deadlines, idempotency, caching |
| [Observers](docs/observers.md) | The two hooks |
| [Execution modes](docs/execution.md) | Blocking and awaited |
| [Testing](docs/guides/testing.md) | Mock transports and contracts |
| [Extending](docs/guides/extending.md) | Protocols and what each must uphold |
| [API reference](docs/reference.md) | Every public name |
| [Compatibility](docs/compatibility.md) | Versions and policy |

## License

MIT.
