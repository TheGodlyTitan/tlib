# Issues and open details

Everything known to be missing, unresolved or deliberately deferred in
Endpoint, recorded while building it. An issue is closed by code and a
test, not by a decision.

Status: `open` needs work, `deferred` is a decision to not do it yet,
`decided` is settled and needs implementing, `question` needs the owner,
`closed` is fixed with a test behind it.

The Congress.gov integration closed five and opened two.
``development/findings/congress.md`` records what it found and why.

---

## Blocking

### 1. Dual-mode declarations must be written twice — `closed`

**2026-12-21:** `python -m endpoint.twin` generates the blocking tree. GitHub was the second consumer this waited for; a test fails when a twin is stale.

Original entry:

An SDK serving both execution modes declares its components twice. Python
has no conditional type, so one declaration cannot resolve to `T` under a
blocking client and `Coroutine[Any, Any, T]` under an async one. Proven,
not assumed: three encodings were tried under mypy and pyright, and only
separate trees type correctly in both modes (`docs/execution.md`).

Duplication is confined to inert declarations — a path, a signature, a
return annotation — because no logic lives in one. Three tokens differ per
class: the base, the decorator, and the name.

**Resolution:** an `unasync`-style generator, the approach `httpcore` and
`elastic-transport` already use. Three substitutions, no statement
rewriting, because a declaration body is `...`.

**Why deferred:** it needs a second real consumer before the generated
form is worth maintaining. Most SDKs need one mode.

**Blast radius:** none. Adding it later changes nothing already written.

---

## Correctness

### 2. Retry is declared but never consumed — `closed`

**2026-12-21:** `RetryPolicy` is implemented and `retry=` is honoured. A `POST` or `PATCH` is repeated only with an idempotency key or `retry=True`.

Original entry:

`@operation(retry=False)` is parsed, stored on `BaseOperation.retry`, and
read by nothing. No retry policy exists.

The declaration was kept because the reference APIs need it to be
expressible: `restart_server` must not be repeated, and 429/503 are the
cases a retry exists for. Shipping the field without the behaviour is a
half-truth in the public surface.

**Resolution:** either implement retries, or remove `retry=` until they
exist. Leaning toward removal — a flag nothing reads is worse than an
absent one.

**Constraint when implemented:** `Request.is_idempotent` already excludes
`POST` and `PATCH`, and `RateLimitError.retry_after` already reads the
header. A retry must honour both, and must never repeat a non-idempotent
call that may have been applied.

### 3. `media_type` on an operation is not enforced — `closed`

**2026-12-21:** Enforced strictly, and sent as `Accept`. An unlabelled response passes. Accepted: proposal 006.

Original entry:

`@operation(media_type="application/zip")` is stored and never compared
against the response's actual `Content-Type`. An operation declaring ZIP
that receives JSON decodes as whatever its model says.

**Resolution:** compare, and raise `ResponseDecodingError` on a mismatch.
**Open question:** strict or advisory? An API that mislabels a body is
common enough that strict may break working code.

### 4. `Mount` builds a fresh component on every attribute read — `decided`

**2026-12-21:** Measured: `client.servers.worlds` takes about 18 µs, against
milliseconds for a request. No cache.

Original entry:

`client.servers.worlds` constructs `Servers` and then `Worlds` each time
it is evaluated. Correct — binding must not leak between uses — but a hot
loop reading the same attribute pays for it repeatedly.

The `RequestPlan` cache absorbs the expensive half; what remains is one
object allocation and a `PathTemplate.join`.

**Resolution:** measure before caching. A per-instance cache keyed by
mount name is easy, but it must not share a bound component between two
callers.

### 5. Streaming is absent — `closed`

**2026-12-21:** `Stream` and `AsyncStream`. The caller owns one, and reading to the end or leaving the `with` block closes it.

Original entry:

No streaming response support. `Response` holds whole bodies in memory, so
a large download is read entirely before it is returned.
`Worlds.download` works because the fixture is a few kilobytes.

**Resolution:** a `stream=True` operation returning a context-managed
body. The lifetime question — who closes it, and when — needs designing in
both modes before any code.

---

## Design questions

### 6. Should `retry` and `media_type` live on the operation at all? — `decided`

**2026-12-21:** Both. The policy is the client's and the operation may opt out or in. The operation's media type is a contract the pipeline enforces.

Original entry:

Both are declared per operation today. A retry policy is arguably a client
concern, and a media type arguably a response-model concern. Issues 2 and 3
are easier to answer once this is.

### 7. Credit metering has no home — `closed`

**2026-12-21:** `on_request` may raise to refuse a call before it is sent.

Original entry:

Scrydex charges per request, and the real SDK enforces a cap before
spending. The sketch cannot: Endpoint has no hook between "request built"
and "request sent" where a budget could be checked and a call refused.

This is the clearest thing the scrydex sketch found. Metering is not
Scrydex-specific — any paid API has it — but a generic "refuse before
sending" hook is close to middleware, which does not exist yet (issue 8).

**Partly answered.** Counting what was *spent* is now possible: an
`on_response` observer sees every response, which is what
`examples/congress/ratelimit.py` does for Congress.gov's allowance.

**Still open:** refusing a call *before* it is sent. An observer runs
after the fact, so a cap cannot be enforced, only watched. That needs the
intercepting half of issue 8.

### 8. No middleware, but the observe-only half now exists — `decided`

**2026-12-21:** No middleware. Refusal, retries, caching and signing each have a fixed place in the engine, so there is no order to define.

Original entry:

A client takes one `on_response` observer, called with every response
before its status is judged. That covers everything which only needs to
*watch*: rate-limit budgets, request counting, logging, timing.

It cannot intercept. No replacing a response, no retrying, no serving
from cache, no touching an outgoing request. Those still want a real
pipeline, and this hook is deliberately not a step toward one -- it has
no ordering contract because nothing in it can change anything.

**Why the observer shipped and the pipeline did not:** this was deferred
because five features wanted the same seam. Two integrations then asked
for the observe-only half and agreed on its shape -- Scrydex for credit
metering, Congress.gov for a rate-limit budget. The intercepting half
still has one consumer per use case, so it stays deferred.

``docs/observers.md`` states the contract.

### 9. The cache module is not wired to anything — `closed`

**2026-12-21:** `cache=` was accepted and ignored. It now revalidates `GET` responses by `ETag`. Entries are kept apart by credential. Accepted: proposal 004.

Original entry:

`endpoint.cache` ships `Cache`, `AsyncCache`, `MemoryCache`, `SQLiteCache`
and `request_key`. The request pipeline does not import it. An SDK must
wire it in itself, and the seam it would wire into does not exist yet
(issue 8).

This is the decision, not an oversight: the core stays cache-unaware. But
until middleware exists, "an SDK wires it in itself" means "an SDK cannot
easily wire it in".

**`AsyncCache` is unexercised.** No test covers it, because nothing
consumes either protocol.

### 10. Pagination is left to the SDK — `closed`

**2026-12-21:** Several SDKs did write the same walk, which was the condition for revisiting. See `paginate` and proposal 003.

Original entry:

Three reference APIs paginate three ways: Minecraft by opaque cursor,
Scrydex by page number, Congress.gov by a complete next-page URL. Each
SDK walks its own pages.

The third strategy arrived and argued for keeping this out of the core
rather than for a shared helper: following a URL, bumping an offset and
passing a cursor have almost nothing in common beyond the loop.
`examples/congress/pagination.py` is ~40 lines on top of
`AsyncClient.follow`, which is the piece the framework did need.

`PaginationError` is now raised -- by that walker, when a server keeps
supplying a next link past a page ceiling.

**Resolution:** leave the strategy to the SDK. Revisit only if two SDKs
write the same walker.

### 11. One host per client — `closed`

**2026-12-21:** A component may declare its own `HOST`. GitHub uploads, the Open-Meteo archive and FRED's CSV use it.

Original entry:

A client resolves exactly one host. Multi-host, regional, tenant-templated
and response-supplied hosts are all unsupported.

Both reference APIs need one host, so this is correct for now. Recorded
because `archive/legacy-notes/hosts-urls-and-endpoints.md` lists nine host
shapes and a reader may expect them.

The client's `bound` parameter covers the narrow case — `ScrydexGame`
fills `{game}` in a mount path that way — but it fills *paths*, not hosts.

### 12. Signed URLs are mostly protected — `closed`

**2026-12-21:** `client.request` sends any method to a complete URL exactly as given, unsigned when it is another origin.

Original entry:

A signed or presigned URL must not have its query reordered, its
parameters re-encoded, or defaults added after signing. Nothing enforces
that.

**Mostly closed.** `Client.follow` sends a complete URL exactly as given:
its query is neither reordered, re-encoded, nor added to. That is the
mechanism this asked for, built for Congress.gov's pagination links and
equally correct for a signed one.

**Still open:** an *operation* cannot be pointed at a signed URL -- only
`follow` can, and it is GET-only. A signed PUT to object storage has no
route through the framework.

---

## Security

### 13. Credentials leak across a transport redirect — `closed`

**2026-12-21:** The premise was wrong: HTTPX does not follow redirects unless told to. The engine now follows them when `MAX_REDIRECTS` is set, and drops credentials at the first other origin.

Original entry:

**Half closed.** `CREDENTIAL_HEADERS` and `same_origin` are no longer
dead: `Client.follow` checks a URL's origin against the client's host and
strips every credential header from a cross-origin request. That path
mattered because a pagination link comes out of a *response body*, and a
body may name any host it likes.

**Still open for transport redirects.** HTTPX still follows a 3xx itself,
with the original headers attached, so an API redirecting to a CDN
forwards the credential. Fixing it means moving redirect handling into
the pipeline, which is a larger change than `follow` was.

**Resolution:** disable transport-level redirect following and handle
redirects in the pipeline, stripping `CREDENTIAL_HEADERS` when
`same_origin` is false. This is the highest-priority open issue.

### 14. No logging, so nothing can leak into it yet — `closed`

**2026-12-21:** The `endpoint` logger records method, URL without query, and status. Tests check that no credential reaches it.

Original entry:

No logging anywhere. When it arrives it must never emit credentials,
signed URLs, or bodies by default.

---

## Infrastructure

### 15. `endpoint/` is gitignored — `closed`

**2026-12-21:** `endpoint/` is tracked in this repository.

Original entry:

The parent repository ignores `endpoint/` under "Future Development", so
none of this is version-controlled. Every checker, test and type
assertion runs green against files git cannot see.

**Resolution:** un-ignore it, or move it to its own repository (which is
open decision 8 in `.local/endpoint/outline.md`).

### 16. No CI — `closed`

**2026-12-21:** The workspace CI runs endpoint's lint, types, tests with a coverage floor, and build.

Original entry:

The verification commands are known and all pass locally. Nothing runs
them automatically.

```bash
ruff check src tests examples
mypy src/endpoint examples/minecraft examples/scrydex examples/jsonplaceholder
pyright
pytest
```

### 17. Coverage is unmeasured — `closed`

**2026-12-21:** Measured: 93% with branches on 2026-12-21.

Original entry:

`pytest-cov` is configured and has not been run. 150 tests pass; what
fraction of branches they reach is unknown.

### 18. `check_style` reports 15 advisory wide lines — `decided`

Lines between the 80-column target and the 88-column hard limit, all of
them aligned route tables, fixture tables or `# type: ignore` pragmas. The layout standard
says to leave them: an alignment column is worth the columns, and ruff
exempts a line that fits once its pragma is dropped. Recorded so the next
reader does not re-litigate it.

### 19. Two `property-io` warnings are suppressed — `decided`

`Param.location` raises `NotImplementedError` as an abstract hook, and
`MockRouter.last` raises `AssertionError` as its documented contract.
Both carry a `style: ignore` with its reason. Judged, not silenced.

### 20. One exception is declared and never raised — `closed`

**2026-12-21:** `DeadlineExceededError` is raised when a deadline passes.

Original entry:

`DeadlineExceededError` is in the hierarchy and nothing raises it. It
stays because the hierarchy is a published contract an SDK subclasses,
and removing a branch later is worse churn than an unraised leaf now. It
becomes live with issue 2.

`PaginationError` is now raised, by the Congress.gov page walker when a
server keeps supplying a next link past its ceiling.

`MULTI_VALUE_STYLES` was removed for the same test and failed it: it had
no contract role and no consumer.

### 21. An error map cannot dispatch on a response body — `closed`

**2026-12-21:** GitHub and Stripe both need it, so `ERRORS` accepts a function of the response.

Original entry:

`ERRORS` maps a status to an exception class. It cannot read the body to
choose between two classes for one status.

Congress.gov answers both a missing key (``API_KEY_MISSING``) and an
invalid one (``API_KEY_INVALID``) with 403, distinguishing them by
``error.code`` alone.

**Not changed.** Both codes mean "fix your key", so one `ApiKeyError`
exposing `code` serves a caller as well as two classes would. Widening
`ERRORS` to accept a callable would turn a mapping into a dispatch
mechanism for a case nothing needs.

**Revisit if** a second API genuinely needs two classes for one status.
One is not a pattern.

### 22. `follow` is GET-only — `closed`

**2026-12-21:** `client.request` takes any method.

Original entry:

`Client.follow` sends a GET. An API handing back a URL to POST to, or a
signed PUT to object storage, has no route through it.

Deliberate for now -- every link the three reference APIs supply is a
GET -- but the restriction is not stated anywhere a caller would see it
before trying.

**Resolution:** take a method, or document the restriction on the method
itself.

### 23. `msgspec` is untested — `closed`

**2026-12-21:** FRED and Stripe run on `MsgspecAdapter`.

Original entry:

`MsgspecAdapter` is written and never exercised; msgspec is not installed.
`DictAdapter` and `PydanticAdapter` are both covered by the reference
clients.

---

### 24. Imperative execution remains unspecified — `closed`

**2026-12-21:** `request()` on clients and components. The criterion is kept and met.

Original entry:

The Phase 02 roadmap calls for imperative operations, but the public API
executes declarative operations; JSONPlaceholder does not require another
interface. Decide whether to retain this criterion and design an
imperative interface, or remove it from the roadmap. No new execution
abstraction has been added without that architectural decision.

---

## Scope boundaries, not issues

Recorded so they are not mistaken for gaps:

| Absent | Why |
|---|---|
| Webhook hosting | Inbound. Out of scope (`archive/legacy-notes/scope-boundaries.md`) |
| WebSockets | A different communication model. Separate package if ever |
| RFC 9111 cache semantics | `hishel` exists |
| OpenAPI generation | Endpoint is for APIs without a usable spec |
| Rate limiting | *Observing* a budget is supported, and `on_request` can refuse a call. Spacing calls out is not |
| Request batching | Not a universal HTTP behaviour |
