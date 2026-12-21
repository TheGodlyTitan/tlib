# Endpoint

Reusable infrastructure for **hand-written** Python API clients. Declare an
API's shape and Endpoint builds the request, sends it, and hands back the
response.

> Status: pre-alpha. The public surface is not stable. See `ISSUES.md` for
> what is missing, unresolved, or deliberately deferred.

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
| Raw `httpx` | A handful of endpoints. Endpoint earns nothing below that |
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
- **Model-agnostic** — pydantic, msgspec, or plain dicts. Nothing inherits
  from Endpoint.
- **Fails before the network** — a missing argument, an unknown keyword or
  an unfilled path placeholder raises before a request is sent.
- **A mock transport** — fixture-driven, request-recording, built from an
  API's own operation manifest.
- **Response observers** — read rate-limit headers or count spend on
  every call without changing a single return type.

One runtime dependency: `httpx`.

## Install

Not published. From a clone:

```bash
pip install -e endpoint[pydantic]
```

## Layout

```text
endpoint/
├── README.md          → this file
├── ISSUES.md          → open issues, deferrals, unknowns
├── pyproject.toml
├── src/endpoint/      → the framework, 17 modules
├── examples/
│   ├── minecraft/     → fictional API: spec, 60+ fixtures, full client
│   ├── jsonplaceholder/ → CRUD and JSON execution example
│   ├── congress/      → api.congress.gov wrapper, real and working
│   └── scrydex/       → scrydex.py's API layer rebuilt on Endpoint
├── tests/             → deterministic tests, no network
├── docs/              → reference documents
├── typecheck.py       → type assertions, read by mypy and pyright
└── archive/           → superseded notes and sketches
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
declares its components twice; `docs/execution.md` explains why that is
unavoidable in Python's type system, and `ISSUES.md` issue 1 covers
generating the second tree instead.

## Reference APIs

Two, because one proves nothing about being API-agnostic.

| | Minecraft | Congress.gov | Scrydex |
|---|---|---|---|
| Real | no | yes | yes |
| Role | the test suite | the agnosticism proof | the consumer |
| State | client + 38 tests, green | **wrapper + 59 tests, green** | sketch + 23 tests, green |

`examples/minecraft/` ships an API spec, a baseline dataset and 60+ JSON
fixtures indexed by a machine-readable `manifest.json`. `from_manifest`
turns that index into a transport serving all 52 operations, so the
reference client is exercised with no network, no key and no server.

`examples/congress/` is a working wrapper for a live, read-only API whose
conventions were not designed to suit this framework — and it changed
five things in it. See `docs/improvements-congress.md`.

## Verification

Everything below passes:

```bash
cd endpoint
ruff check src tests examples                      # clean
mypy src/endpoint examples/minecraft \
     examples/scrydex examples/jsonplaceholder     # clean, --strict
npx pyright                                        # 0 errors
pytest                                             # no network required
```

And the parent repository's own checkers:

```bash
python ../.agents/skills/python-standards/scripts/check_style.py \
    src tests examples                  # 0 errors, 13 judged warnings
python ../.agents/skills/python-standards/scripts/check_naming.py \
    src/endpoint                        # 0 errors, 0 warnings
python ../.agents/skills/python-standards/scripts/check_imports.py \
    src --root endpoint                 # 0 violations
python -I ../.agents/skills/python-standards/scripts/lint_docs.py \
    src examples --root .               # 0 errors
```

`typecheck.py` is not a test module. It holds `reveal_type` assertions that
only a type checker can verify — the descriptors' whole promise is that a
declared signature survives them.

## Documentation

| Document | Covers |
|---|---|
| `docs/operations.md` | Declaring calls, parameter binding, markers, response models |
| `docs/execution.md` | The two modes, what is shared, why declarations are not |
| `docs/observers.md` | The `on_response` contract, and what it deliberately cannot do |
| `docs/improvements-congress.md` | What the third integration found and changed |
| `docs/reference/congress.md` | The Congress.gov design sketch |
| `examples/congress/README.md` | Using the Congress.gov wrapper |
| `examples/minecraft/API.md` | The fictional API's route table and contracts |
| `ISSUES.md` | What is missing and what was deferred |

## License

MIT.
