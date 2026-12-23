# Endpoint — Documentation Outline

Status: pre-implementation. This document is the map, not the design. Every
section names what the eventual document owns and what must be decided before
it can be written. Nothing here is a commitment.

## 1. Identity

### What it is

A Python library for **hand-writing** API clients: you declare an API's shape
(hosts, namespaces, resources, operations, parameters, errors) and Endpoint
builds the request, executes it, and hands back the response. You keep
authorship of the SDK; Endpoint removes the plumbing underneath it.

### What it is not

| Not | Because |
|---|---|
| An HTTPX replacement | HTTPX is the transport. Endpoint sits above it. |
| A codegen tool | No OpenAPI spec is consumed. The developer writes classes. |
| A model/validation framework | The SDK picks pydantic, msgspec, dataclasses or dicts. |
| A server/router framework | Outbound only. No inbound dispatch, no webhook hosting, no WebSockets. |
| A collection of integrations | API-agnostic. Zero provider knowledge in the package. |

### The one-line claim

> Declarative structure for API clients whose APIs have no usable spec.

That is the whole niche, and it must be stated plainly in the README. The
honest competitive position:

| Alternative | When it wins | Where Endpoint fits |
|---|---|---|
| Raw `httpx` | One-off calls, a handful of endpoints | Endpoint loses; don't pretend otherwise |
| `openapi-python-client`, Stainless, Speakeasy | The API publishes a good spec | Endpoint loses; say so in the README |
| `uplink`, `slumber`, `tapioca` | Flat APIs, few nested resources | Endpoint wins on nesting, binding and typing; these are largely stalled |
| Hand-rolled `BaseClient` per SDK | Always available, always rewritten | This is the actual competitor. Endpoint's job is to be the thing you'd have written anyway |

Being explicit about where Endpoint loses is what makes the claim credible.
A README that says "use codegen if you have a spec" earns more trust than one
that doesn't.

### What it represents for scrydex.py

scrydex.py currently owns its own infrastructure:

| Today | Lines | Would Endpoint own it? |
|---|---|---|
| `src/scrydex/core/namespace.py` | 1095 | Partly — path building and request dispatch; **not** game knowledge, language handling, sync plans |
| `src/scrydex/core/resource.py` | 958 | Partly — the page walk and the retrieval contract; **not** repositories, coverage, storage reads |
| `src/scrydex/api/` | ~400 | Mostly — transport, headers, status mapping, request keys |
| `src/scrydex/errors.py` | 531 | The generic half only. The Scrydex-specific half stays |
| `src/scrydex/storage/` | ~2500 | No. This is Scrydex's product, not infrastructure |

The honest read: Endpoint would absorb maybe 600–900 lines of today's 22k, and
scrydex.py would gain a dependency it also maintains. **Extraction is not the
payoff.** The payoffs, in order:

1. **A second consumer forces real boundaries.** `core/resource.py` knows about
   coverage, repositories, storage and metering. An API-agnostic reimplementation
   cannot, and that constraint is the actual value — it tells you which of those
   couplings were necessary and which were merely convenient.
2. **A portfolio artifact.** A reusable framework with two reference integrations
   reads very differently from one SDK.
3. **Reuse, eventually.** Third.

The risk, stated once: scrydex.py is the only real user. A framework with one
user is a refactor wearing a costume. The Congress integration is not optional
polish — it is the thing that makes this a framework rather than scrydex's
`core/` with extra steps.

### What it represents as an open-source project

| Dimension | Position |
|---|---|
| License | MIT (matches scrydex.py's existing LICENSE) |
| Audience | SDK authors, not application developers |
| Dependencies | `httpx` only. Everything else optional/extra |
| Python | Decide: 3.11+ (broad) vs 3.12+ (PEP 695 generics, already used in scrydex.py's `core/`) |
| Name | Unresolved. `endpoint` is generic and likely contested on PyPI |
| Repo | Unresolved: monorepo subdirectory vs separate repo |

Adoption is treated as a real goal, not a nice-to-have — that is what the §3.3
decision to ship sync alongside async buys, and it is the most expensive line in
the project. The forecast is still sober: declarative client frameworks have
repeatedly failed to reach critical mass in Python (`uplink`, `tapioca`,
`slumber` are all stalled) because codegen ate the spec'd-API case and `httpx` is
good enough for the rest.

What that implies, given the cost is being paid: the things that actually drive
adoption for a library in this niche are a README that admits where it loses, two
working reference integrations, and `endpoint.testing` — not feature count.
Stage 1's gate (§7) is deliberately "the minecraft client runs green in both
modes", not "the roadmap is complete".

## 2. Documentation map

Mirrors scrydex.py's `docs/` convention: one document per subsystem, each
owning its own reference material, cross-linking rather than repeating.

```text
endpoint/docs/
├── README.md             → What it is, what it is not, install, 20-line example
├── architecture.md       → Layers, the one-way import rule, the request pipeline
├── concepts.md           → Client / Namespace / Resource / Operation / Host / Request / Response, defined once
├── clients.md            → Construction, configuration, lifecycle, injection, context managers
├── execution.md          → Sync vs async clients, what is shared, what is split, the transport pair
├── hosts.md              → Host registration, selection, precedence, URL composition
├── namespaces.md         → Mounting, path templates, static and partial binding, `.bind()`
├── resources.md          → Resource definition, nesting, inherited path parameters
├── operations.md         → `@operation`, signature binding, `Annotated` params, imperative `execute()`
├── auth.md               → Auth protocol, built-ins, credential boundaries, redirect safety
├── responses.md          → Response object, media types, decoding, the model adapter
├── errors.md             → Exception hierarchy, status mapping, SDK extension
├── pagination.md         → Strategies, what Endpoint provides vs what the SDK supplies
├── caching.md            → The Cache protocol, built-ins, middleware wiring, what it deliberately is not
├── testing.md            → Mock transport, fixture-driven tests, the reference APIs
├── extending.md          → Middleware, custom transports, custom adapters
└── reference/
    ├── minecraft.md      → The fictional API (exists: notes/minecraft/)
    └── congress.md       → The real API (exists: notes/congress/example.md)
```

The current `notes/legacy/*` map onto these roughly 1:1 and should be treated as
drafts to be superseded, not documents to be maintained in parallel.

## 3. Implementation outline

Each subsystem: what it owns, the decision that blocks it, the smallest version
that works.

### 3.1 Declaration model — blocks everything else

Two incompatible directions exist in `src/`:

**A. Imperative composition** (`src/sketch_1.py`)

```python
self.users = UsersResource(transport=self._transport, namespace=ns, path="users")
user = client.users.get("u1")
inv  = client.users("u1").inventory.get()
```

Resources are constructed with injected collaborators; `_bind()` and `_child()`
build children at runtime. Plain Python, trivially typed, no magic. Verbose, and
every resource restates its wiring.

**B. Declarative descriptors** (`src/sketch_2.py`, minecraft, congress)

```python
class Bills(Namespace[Bill]):
    @resource(path="/{congress}/{bill_type}/{bill_number}/actions")
    def actions(self) -> Actions: ...

    @operation(OpMethod.GET, "/{congress}")
    def list_by_congress(self, congress: int, limit: int = 20) -> BillPage: ...
```

Method bodies are empty; the decorator synthesizes behavior from the signature
and return annotation. Reads beautifully. Requires signature introspection, the
descriptor protocol, and type machinery that must survive mypy and pyright.

The congress notes already flag the hazard: *"bound attributes expose instances,
not ordinary callable methods. Static typing must reflect this descriptor
behavior."* That sentence is the hardest problem in the project.

**DECIDED: B, gated on the typing spike (§5).** The spike must prove that
`congress.bills.bind(congress=119).actions.list()` type-checks end to end under
mypy *and* pyright with no `# type: ignore` in user code. If it can't, the
project's central promise doesn't hold and A becomes the answer.

### 3.2 Namespace and Resource — both kept, under a mechanical rule

Across every sketch, both carry `path`, `auth`, `errors`, `@operation`, child
mounts, a generic model parameter and `.execute()`. The only visible difference:

- `Namespace` is mounted on a `Client` and tends to hold children.
- `Resource` is mounted on a `Namespace` and tends to be a leaf.

Both are tendencies, not rules — `Worlds(Resource[World])` in the minecraft
sketch has its own path parameters and could hold children tomorrow.

**DECIDED: keep both.** The distinction then has to be stated as a rule a user
can apply without guessing. Proposed:

> A **Namespace** is mounted on a Client and owns a path from the host root.
> A **Resource** is mounted on a Namespace or another Resource and owns a path
> relative to its parent. Nothing else differs — same operations, same error
> maps, same generic model parameter, same `.bind()`.

The test a user applies: **can this component be reached directly from the
client, without going through another component?** Yes → Namespace. No →
Resource.

Checked against the existing sketches:

| Component | Mounted on | Type | Consistent? |
|---|---|---|---|
| `Bills`, `Members`, `Congresses` | `Congress` client | Namespace | yes |
| `BillCollection` (as `house_bills`) | `Congress` client | Namespace | yes |
| `Actions`, `Summaries`, `Cosponsors` | `Bills` / `BillCollection` | Resource | yes |
| `Servers` | `MinecraftClient` | Namespace | yes |
| `Worlds`, `ServerPlayers`, `ServerSettings` | `Servers` | Resource | yes |

Every sketch already obeys it, which is the main argument for this rule over a
cleverer one.

**Make the rule self-enforcing, not documentation.** `@namespace()` is valid
only on a `Client` subclass; `@resource()` is valid only on a `Namespace` or
`Resource` subclass. Violations raise `DefinitionError` at class-definition
time. A rule a type checker or an import can enforce never becomes a FAQ.

Consequence to accept: a component usable at both depths must be declared once
and mounted twice, or subclass a shared base. `BillCollection` is already that
case — it mounts on the client as a Namespace, and its own `@resource` children
sit beneath it. Keep an eye on whether this forces duplication during the
Congress integration; if it does, revisit.

### 3.3 Execution model — sync and async, both from v0

**DECIDED: both, first-class, from the start.** This matches the legacy notes
and treats OSS adoption as a real goal rather than a nice-to-have. Accepted cost:
roughly double the execution code, tests and docs.

The architectural rule that keeps the cost at *double* rather than *squared*:

> **Declarations are shared. Execution is split.** An `@operation` is inert
> data — method, path template, parameter bindings, status, error map, response
> model. It does not know whether a blocking or awaitable transport will consume
> it. Only the Client, the Transport and the bound call site differ.

```text
Declaration (shared, written once)
    Namespace / Resource / @operation / @resource / auth / errors / models
        │
        ├── Client      ──> SyncTransport  ──> httpx.Client
        └── AsyncClient ──> AsyncTransport ──> httpx.AsyncClient
```

#### The interaction with §3.1 — this is now the hard part

Combining "shared declarations" with "declarative descriptors" creates a problem
neither has alone. The same decorated method must type as `BillPage` when
mounted under a sync client and `Awaitable[BillPage]` when mounted under an
async one:

```python
class Bills(Namespace[Bill]):
    @operation(OpMethod.GET, "/{congress}")
    def list_by_congress(self, congress: int) -> BillPage: ...

sync_client.bills.list_by_congress(119)         # -> BillPage
await async_client.bills.list_by_congress(119)  # -> BillPage, but awaitable
```

Codegen SDKs (OpenAI, Anthropic, anything Stainless-built) solve this by
emitting two complete parallel class trees — duplication is free when a
generator writes it. Endpoint is hand-written, so it has to pick:

| Option | Shape | Cost |
|---|---|---|
| Duplicate trees | `Bills` and `AsyncBills`, declarations written twice | Honest and trivially typed; doubles the SDK author's work — the exact thing Endpoint exists to remove |
| Shared declaration, two mounts | One `Bills`; the descriptor returns a sync- or async-bound object depending on the client it was mounted on | Clean at runtime, near-impossible to express in the type system without a plugin |
| Declaration/façade split | `Bills` holds only declarations; `@namespace` on a `Client` synthesizes the sync view, on an `AsyncClient` the async view, with the return type parameterized on the client | Most promising, least proven — this is what the spike must settle |

**This moves the §5 typing spike from important to blocking.** Its scope now
includes sync *and* async views of one declaration, and its kill criterion
widens: if no option types cleanly, the choice is between duplicate trees
(keeping declarative syntax, losing the "write it once" promise) and imperative
composition (§3.1 option A, where sync/async duality is trivial because the user
writes the call).

### 3.4 Transport

```text
Transport (Protocol)
├── HTTPXTransport        → the default
└── MockTransport         → fixture-driven, ships in endpoint.testing
```

Smallest version: a one-method protocol, `send(request) -> response`. Resist
forwarding HTTPX's surface. Injection of an externally-managed
`httpx.AsyncClient` is the one feature worth having on day one — it is what makes
the library embeddable.

**Decision needed:** does the Response object expose the raw `httpx.Response`?
Recommendation: yes, under a clearly-named attribute. Hiding it buys nothing and
costs every escape hatch.

### 3.5 Hosts and URLs

`notes/legacy/hosts-urls-and-endpoints.md` is the most thorough document in the
set and also the largest scope trap — nine host types, six query conventions,
signed URLs, Unix sockets, IDNs.

Smallest version that serves both reference APIs:

- One host per client, set as a class attribute or constructor argument.
- Path templates with `{param}` substitution, encoded per segment.
- Query encoding delegated to HTTPX.
- Client-level default query params (Congress needs `format=json`).

Everything else — multi-host, regional, tenant, dynamic, signed-URL preservation
— deferred until an integration demands it. One non-negotiable goes in from the
start: **never forward credentials across a redirect to a different origin.**
That is a security property, not a feature.

**Decision needed:** confirm single-host v0.

### 3.6 Parameter binding — the second spike

```python
@operation(OpMethod.GET, "/{world_id}/download")
def download(self, server_id: str, world_id: str) -> bytes: ...
```

Rules the implementation must settle:

| Question | Note |
|---|---|
| Path vs query inference | Name matches a `{placeholder}` in the mount or operation path → path; otherwise → query? |
| Explicit override | `Annotated[int, Query()]` / `Path()` / `Body()` — present in the minecraft sketch |
| Inherited parents | `server_id` is declared on `Worlds.path`, supplied by the operation signature or by `.bind()` |
| Body detection | By name `body`, by `Body()` annotation, or both |
| Unresolved placeholders | Must fail before any network call |
| Binding conflicts | A static mount binding must not be silently overridden by a dynamic one |
| Defaults | Is an unsupplied default sent, or omitted? (Congress `limit=20` — sending it is wrong if the API's own default differs) |

Inference is a feature *and* a footgun. Suggestion: make inference the
convenience and `Annotated` the contract, then make every doc example use
`Annotated` so the inference rules are never load-bearing in user code.

**Decision needed:** how much inference, and what fails loudly.

### 3.7 Response handling and the model adapter

Three incompatible sketches:

| Sketch | Approach | Verdict |
|---|---|---|
| `models/adapter.py` | A `Protocol` with `decode`/`decode_list` | Keep. This is the contract |
| `models/basic.py` | Explicit `DictAdapter`, `PydanticAdapter`, `MsgspecAdapter` | Keep. Explicit, ~40 lines, obvious |
| `models/smart.py` | Runtime duck-type sniffing for pydantic/msgspec/dataclass with lazy imports | **Delete.** 141 lines guessing what the author already knows |

`smart.py` is the clearest piece of over-engineering in the tree. The author of
an SDK knows which model library they chose; making them write
`adapter = PydanticAdapter()` is one line and removes every detection branch,
every lazy import, and every failure mode where sniffing guesses wrong.

Default when no adapter is set: return parsed JSON (`dict` / `list`). Zero
dependencies, zero magic, and it is what the legacy notes already recommend.

**Decision needed:** confirm `smart.py` dies.

Also unresolved: envelope extraction. Congress returns `{"bills": [...],
"pagination": {...}}`; Scrydex returns `{"data": ...}`. The legacy notes say
envelope extraction is SDK work, and the congress sketch agrees by typing
operations as `-> BillPage` (the envelope itself) rather than `-> list[Bill]`.
That is the right answer and should be stated as a rule, not left implicit.

### 3.8 Errors

The hierarchy in `notes/README.md` is already good and more developed than the
one in `notes/legacy/responses-and-errors.md`. Resolve the duplication in favour
of the former. Two mechanisms needed:

- Default status → exception mapping (400 → `BadRequestError`, etc.).
- Per-component and per-operation overrides: `errors={404: ServerNotFoundError}`,
  as in the minecraft sketch.

Constraint: never assume an error-body schema. Expose the raw body, and the
decoded JSON if it decodes; let the SDK read its own fields.

Naming collision to settle: `TransportTimeoutError`, `ConnectionError` and
`TimeoutError` shadow builtins. Prefix them.

### 3.9 Caching — the contradiction

`notes/legacy/extensibility-and-capabilities.md` ranks caching **Low** priority,
"outside fundamental request execution". Meanwhile `endpoint/src/cache/` contains
four implementations, and caching is *the stated reason scrydex.py exists*
("implements the API, and a cache system to decrease total api calls").

The notes and the sketches disagree, and the primary consumer sides with the
sketches.

**DECIDED: an optional `endpoint.cache` module.** It ships the `Cache` protocol
and `MemoryCache`; the SDK wires it in through middleware. The core request
pipeline has no cache awareness, so the library stays small while the four
`src/cache/*.py` sketches survive as real deliverables.

**DECIDED: the response-cache / data-store split is the boundary.** Two
different things are called "cache" in this project and conflating them is how
Endpoint would end up owning a 1.7 GB database:

| | Response cache | Data store |
|---|---|---|
| Shape | key → bytes, TTL | normalized rows, indices, coverage |
| Keyed by | method + URL + params | domain identity (card id, expansion) |
| Queried by | exact key only | search, filter, sort, joins |
| Invalidation | TTL expiry | sync plans, coverage windows |
| Sketched in | `endpoint/src/cache/*.py` | `scrydex/storage/` (~2500 lines) |
| Owner | `endpoint.cache` | scrydex.py, permanently |

Endpoint owns the left column and never the right. Consequences for the module:

- The protocol stays four methods — `get`, `set`, `delete`, `clear` — exactly as
  `src/cache/memory.py` already sketches. Structural typing means Django, Redis
  and diskcache adapters need no inheritance, which `src/cache/django.py` and
  `src/cache/postgres.py` already demonstrate.
- `MemoryCache` ships (stdlib only). `SQLiteCache` ships if it stays under ~50
  lines, as sketched. Postgres and Django stay in the docs as examples, not code.
- Async: the protocol needs an awaitable counterpart for the async client
  (`AsyncCache`), or one protocol whose methods may return awaitables. Decide
  alongside §3.3 — the same shared-declaration problem applies.
- Cache-key construction (`BaseCache.make_key`) must be overridable. Scrydex
  already has its own `request_key` in `api/`; the SDK must be able to supply it.
- **Not** doing: HTTP cache-control semantics, `Vary` handling, conditional
  requests, negative caching. If someone wants RFC 9111, `hishel` already exists.

### 3.10 Testing infrastructure — the underrated differentiator

`notes/minecraft/` ships 60+ JSON fixtures and a machine-readable
`manifest.json` indexing every operation to its method, path template, example
path, query params, request body and response fixture. That manifest is already
a mock-server specification.

```text
endpoint.testing
├── MockTransport       → serves fixtures, records requests
├── from_manifest()     → builds a MockTransport from a manifest.json
└── assertions          → asserts the request Endpoint actually built
```

Cheap to build, makes Endpoint testable without network, and gives SDK authors
something codegen tools don't ship. It deserves promotion from Stage 2 to
Stage 1.

### 3.11 Deferred

Middleware, retries, rate limiting, pagination helpers, instrumentation,
streaming, batching, multi-host, webhooks, WebSockets. Named so they are visibly
deferred rather than forgotten. Each returns only when a reference integration
cannot be written without it.

## 4. What the reference APIs are for

| | Minecraft (fictional) | Congress.gov (real) |
|---|---|---|
| Exists | Fixtures + manifest + API.md, no infra | Design sketch only |
| Exercises | Bearer auth, cursor pagination, writes, actions, multipart, binary, 204, nested resources | API-key auth, offset pagination, named envelopes, static/partial mounts, reusable components, alias-aware models |
| Network | Never. Fixture-driven | Real, rate-limited, key required |
| Role | The test suite | The agnosticism proof |

Scrydex is the third and is not a validator — it is the consumer. If Endpoint
only ever fits Scrydex, it isn't a framework.

Minecraft's `API.md` plus `manifest.json` already specify a complete API surface.
Writing the Endpoint client for it against `MockTransport` is the fastest way to
discover what the declaration model actually needs.

## 5. Spikes before design

Two questions should be answered with throwaway code before any spec is written.
Both are cheap, and the first is now **blocking** — the §3.1 and §3.3 decisions
together depend on an answer it is the only thing that can give.

### Spike 1 — descriptor typing across sync and async (blocking)

Write no framework. Write the smallest possible `@operation` / `@resource` /
`@namespace` that makes this file type-check, then run mypy `--strict` and
pyright `--strict` over it:

```python
class Actions(Resource[BillAction]):
    @operation(OpMethod.GET, "/")
    def list(self, limit: int = 20) -> ActionPage: ...

class Bills(Namespace[Bill]):
    @resource(path="/{congress}/{bill_type}/{bill_number}/actions")
    def actions(self) -> Actions: ...

    @operation(OpMethod.GET, "/{congress}")
    def list_by_congress(self, congress: int) -> BillPage: ...

class Congress(Client):
    @namespace(path="/{version}/bill", version="v3")
    def bills(self) -> Bills: ...

class AsyncCongress(AsyncClient):
    @namespace(path="/{version}/bill", version="v3")
    def bills(self) -> Bills: ...          # same declaration class

reveal_type(Congress().bills.list_by_congress(119))
# want: BillPage

reveal_type(AsyncCongress().bills.list_by_congress(119))
# want: Coroutine[Any, Any, BillPage]

reveal_type(Congress().bills.bind(congress=119, bill_type="hr", bill_number=1).actions.list())
# want: ActionPage
```

Must hold, all four: both checkers agree; `.bind()` preserves inference through
nesting; the *same* `Bills` class yields both a sync and an awaitable view; and
no `# type: ignore` anywhere in the user-side file.

**Kill criteria, in order of what each forces:**

| Fails | Forces |
|---|---|
| Sync/async duality only | Duplicate class trees (`Bills` / `AsyncBills`) — declarative syntax kept, "write it once" lost |
| `.bind()` inference through nesting | Either explicit re-annotation at bind sites, or §3.1 option A |
| Both checkers at all | §3.1 option A (imperative), where sync/async duality is free |

Budget this honestly — it is a typing problem, not a feature, and it is the one
place where a day spent now saves a rewrite.

### Spike 2 — signature binding

Can path/query/body be derived from a signature unambiguously across the full
minecraft (`notes/minecraft/API.md`) and congress operation sets? Run it against
the awkward cases already visible in the sketches: `Members.list_by_state`
(`/{state_code}`) versus `Members.retrieve` (`/{bioguide_id}`) — same shape,
different meaning; `Worlds.list(server_id, limit, cursor)` — one inherited path
param, two queries, no annotations.

**Kill criterion:** if per-operation escape hatches are needed to make it work,
inference becomes opt-in and `Annotated` becomes the documented contract (§3.6).

## 6. Decisions

### Settled

| # | Decision | Where |
|---|---|---|
| 1 | Declarative descriptors (`@namespace` / `@resource` / `@operation`), gated on spike 1 | §3.1 |
| 2 | Keep Namespace *and* Resource, under the reachable-from-client rule, enforced at class definition | §3.2 |
| 3 | Sync and async both first-class from v0; declarations shared, execution split | §3.3 |
| 4 | Caching as an optional `endpoint.cache` module; response cache only, never a data store | §3.9 |

### Open, ranked by blast radius

| # | Decision | Where | Note |
|---|---|---|---|
| 5 | How sync/async views of one declaration are typed | §3.3 | Spike 1 answers this. Blocking |
| 6 | Parameter inference: how much, and what fails loudly | §3.6 | Spike 2 answers this |
| 7 | `Cache` protocol: separate `AsyncCache`, or one protocol returning awaitables | §3.9 | Same shape as #5; decide together |
| 8 | Repository: monorepo subdirectory or separate repo | §1 | Affects CI, versioning, how scrydex depends on it |
| 9 | Name: keep `Endpoint` or rename | §1 | Check PyPI before committing to docs |
| 10 | Python floor: 3.11 or 3.12 | §1 | 3.12 buys PEP 695 generics, already used in `scrydex/core/` |
| 11 | Confirm `models/smart.py` is deleted | §3.7 | Recommended: yes |
| 12 | Confirm single-host v0 | §3.5 | Recommended: yes |
| 13 | Does `Response` expose the raw `httpx.Response` | §3.4 | Recommended: yes, named attribute |

## 7. Suggested staging

Replaces the 13-item Stage 1 in `notes/legacy/development-roadmap.md`, which is
a product release rather than a foundation.

| Stage | Contents | Done when |
|---|---|---|
| 0 | Spike 1 (blocking) and spike 2 (§5) | Both answered, declaration model and typing strategy fixed |
| 1 | Client + AsyncClient, one host, Namespace/Resource, `@operation`, path/query/body binding, both HTTPX transports, `MockTransport`, Response, error hierarchy, bearer + API-key auth | The full minecraft client runs green against fixtures, **in both execution modes** |
| 2 | Congress integration, `.bind()`, static and partial mounts, model adapter protocol | Congress returns real data with no Congress-specific code in Endpoint |
| 3 | `endpoint.cache` — protocol, `MemoryCache`, middleware wiring | A cached operation makes one network call for two identical invocations, provable via `MockTransport`'s request log |
| 4 | Scrydex migration | `scrydex/core/` is thinner and nothing regressed |
| 5 | Whatever stages 1–4 proved was missing | — |

Stages 1 and 2 overlap in reality — `.bind()` shows up in the minecraft usage
sketch too. The split is about which integration is the *gate*, not about strict
feature isolation.

Stage 1 doubling in scope is the direct cost of the sync+async decision, and
`MockTransport` is what keeps it affordable: the minecraft suite is the same
fixtures run twice, so the sync and async surfaces are verified against one set
of expectations rather than two.

Rule, carried from the existing roadmap and worth keeping: do not implement a
capability before an integration cannot be written without it.
