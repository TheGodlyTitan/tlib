---
name: Corvid Freight
status: complete
---
# Endpoint - Adoption Review

A review of Endpoint from the seat of a platform team deciding whether to
build an official, large-scale Python SDK on it. Written 2026-12-25 against
`main` at `5a10cd0`.

The company and its API are invented. Every finding about Endpoint is real:
each one names the file and line, the test, or the workaround behind it.
Where something is a suspicion rather than a result, it says so.

## Contents

1. [Verdict](#verdict)
2. [The scenario](#the-scenario)
3. [How the review was done](#how-the-review-was-done)
4. [The port, in brief](#the-port-in-brief)
5. [What already works well](#what-already-works-well)
6. [Improvements, by priority](#improvements-by-priority)
7. [Why developers might choose something else](#why-developers-might-choose-something-else)
8. [What Endpoint should leave out](#what-endpoint-should-leave-out)
9. [Recommended order of work](#recommended-order-of-work)

## Verdict

**Not today.** The team would not build the official Corvid SDK on Endpoint
as it stands, and would revisit after four changes.

The core is good. Declarations are tidy, retries are careful with mutations,
credentials are guarded, and the test kit is better than most hand-written
SDKs ever get. None of that is the problem.

Three things stop an on-call engineer from signing off:

1. **A deadline is not a hard limit.** A call given `deadline=1.0` returned
   successfully after 10 seconds against a server that sent its body slowly.
   The docs promise the opposite. An SDK whose time limits can be outrun
   cannot protect the callers that depend on it.
2. **Failures are invisible to the hooks, and no hook knows which operation
   ran.** A connection that drops three times fires `on_request` three times
   and `on_response` zero times. There is no way to count timeouts by
   operation without wrapping the transport, and even then the request does
   not say which operation it belongs to.
3. **There is no release to depend on.** Endpoint is `0.1.0`, pre-alpha, not
   on PyPI, and its compatibility policy is marked "proposed". An official
   SDK cannot pin to a workspace folder.

The fourth change is not a blocker on its own, but the team would hit it in
the first month: there is no place to wait before a request is sent, so
client-side rate limiting and early token renewal both need a hand-built
transport wrapper.

**What would change the answer:** fix the deadline, give hooks the operation
and the failures, publish a release under the compatibility policy, and add
one awaitable step before sending. With those, Endpoint becomes a credible
choice for an API **without** a good OpenAPI spec. For an API **with** one,
like Corvid's, a generator remains the stronger default, as Endpoint's own
README already says.

## The scenario

**Corvid Freight** runs a parcel and freight network. Its public REST API
books shipments, quotes rates, prints labels, streams tracking events and
moves bulk data in and out. The platform team must ship and maintain the
official Python SDK.

| Need | Detail |
|---|---|
| Surface | About 380 operations over 40 resources. An OpenAPI 3.1 spec exists and is mostly accurate |
| Users | Warehouse systems (3PLs), e-commerce platforms acting for their merchants, Corvid's own data teams, and batch jobs |
| Volume | Billions of API calls a day across all clients. One busy integrator process runs about 2,000 requests a second with 500 in flight |
| Modes | Both. Web apps and workers use `asyncio`; scripts and notebooks block |
| Auth | OAuth2 client credentials with 60-minute tokens. Platform partners add a `Corvid-Account` header to act for one of up to 50,000 merchants |
| Rate limits | Per account, token bucket. IETF `RateLimit-*` headers, `429` with `Retry-After` |
| Pagination | Opaque cursors, up to 1,000 items a page, pages of 1 to 4 MB |
| Payloads | Most bodies about 2 KB. Labels about 200 KB of PDF. Bulk imports up to 2 GB of NDJSON. Exports of several GB |
| Regions | `us`, `eu` and `ap` hosts. EU customers' data must only go to the `eu` host |
| Reliability | 99.95% availability target. Every call needs a firm time limit. `POST` takes an `Idempotency-Key` |
| Compliance | SOC 2 and GDPR: no tokens or personal data in logs. Support works from the `Request-Id` header |
| Operations | The SDK team is paged when it misbehaves, so they need per-operation metrics, including timeouts and dropped connections |

These are ordinary needs for an API of this size, not ones picked to make
Endpoint fail.

## How the review was done

1. **Read first.** The README, every page in `docs/`, the open and closed
   issue lists, the `stripe` and `github` examples, and the engine, client,
   auth, retry, transport and testing source.
2. **Ran the suite.** `PYTHONPATH=src pytest tests` on Python 3.13 with
   `httpx2` 2.13.1 and `pydantic` 2.13.5: **3,026 passed, 16 skipped**. One
   test and five modules need `msgspec`, which was not installed, so they did
   not run. Nothing else failed.
3. **Built a throwaway port.** A sketch of the Corvid SDK on Endpoint's real
   API (`AsyncClient`, `AsyncResource`, `@operation`, `@mount`, `RetryPolicy`,
   `RequestOptions`, an OAuth `refresh`), run against a small local mock
   server written with the standard library. The scripts lived outside the
   repository and are not committed. Every result below came from them, on
   one machine. They are behaviours, not benchmarks.
4. **Checked the alternatives' current docs** on 2026-12-25.

## The port, in brief

The shape of the client, using Endpoint as documented:

```python
class AsyncShipments(AsyncResource[Shipment]):
    PATH = "/shipments"

    @operation.get("/", next_page=next_shipments)
    def list(
        self,
        limit:   Annotated[int, Query()]        = 100,
        cursor:  Annotated[str | None, Query()] = None,
        options: RequestOptions | None          = None,
    ) -> ShipmentPage: ...

    @operation.post("/")
    def create(
        self,
        body:    Annotated[NewShipment, Body()],
        options: RequestOptions | None = None,
    ) -> Shipment: ...


class AsyncCorvid(AsyncClient):
    HOST               = "https://api.us.corvid.example/v3"
    ADAPTER            = PydanticAdapter
    ERROR_BASE         = CorvidError
    IDEMPOTENCY_HEADER = "Idempotency-Key"
    HEADERS            = {"Corvid-Version": "2026-10-01"}

    @mount()
    def shipments(self) -> AsyncShipments: ...


async with AsyncCorvid(auth=ClientCredentials(...), deadline=10,
                       retry=RetryPolicy(max_attempts=4)) as api:
    async for shipment in api.shipments.list.items(limit=1000):
        ...
```

How each hard part went:

| Part of the scenario | Result |
|---|---|
| Resources, cursor pages, `.items()` | **Helps.** Seven items over three pages, with only a one-line `next_page` function |
| Idempotent `POST`, retries, `Retry-After` | **Helps.** 150 concurrent requests against a 50-a-second limit: 97 were answered `429`, every call still succeeded after waiting as told |
| Token expiry under load | **Helps, with a cost.** 40 calls in flight when the token expired: one renewal for all 40, no failures, but all 40 were refused once first |
| Version and partner headers | **Helps.** `HEADERS` and `RequestOptions(headers=...)` |
| Regions and data residency | **Helps.** One client per region via `host=`. Failover between regions is the SDK's own code, which is right |
| Many merchants | **Helps.** A client per merchant is cheap (see below). Sharing one connection pool needs care (Improvement 7) |
| Time limits | **Stuck.** The deadline can be outrun (Improvement 1) |
| Per-operation metrics and tracing | **Workaround.** A wrapping transport sees every attempt but not the operation (Improvement 2) |
| Client-side pacing | **Workaround.** A wrapping transport that spaces requests removed all 97 `429`s (Improvement 4) |
| Renewing a token early | **Stuck without a side task.** `apply` may not do I/O (Improvement 5) |
| 2 GB bulk import | **Stuck.** A plain body must be `bytes` in memory (Improvement 6) |
| Webhooks, live tracking socket | Planned as `endpoint.ext.webhook` and `endpoint.ext.websocket`. Not judged here |

## What already works well

These are reasons to want Endpoint, and none should be lost while fixing the
rest.

- **Mutations are safe by default.** `POST` and `PATCH` are never repeated
  without an idempotency key or an explicit `retry=True`
  (`src/endpoint/engine/attempts.py:141-148`). One call keeps one key across
  retries. Generated SDKs often get this wrong.
- **Retry behaviour is thoughtful.** Full jitter, `Retry-After` honoured and
  never shortened, a shared `RetryBudget` so an outage does not multiply
  traffic, and `reset_after` for APIs that only report when a limit resets.
  The burst test above confirmed the waits work under concurrency.
- **Token renewal is coalesced.** Forty refused calls caused one token fetch,
  not forty (`src/endpoint/engine/renewal.py:25-80`).
- **Credentials are guarded.** They are dropped at the first hop to another
  origin and stay off for the rest of the chain. `Request`, `Response` and
  `Runtime` hide headers, query and body in their `repr`. Endpoint's own log
  carries no headers or queries (`docs/guides/authentication.md`, "What is
  guaranteed"). This matches the compliance needs above.
- **Mistakes fail before the network.** Missing arguments, unknown keywords
  and unfilled path placeholders raise before anything is sent.
  `check_operations` resolves every declaration in a test without sending.
- **A real test kit.** `MockTransport` with scripted failures,
  `uncalled_operations` to prove coverage, and `list_operations`, which
  returns each operation's name, method and full path template. That last one
  makes a spec comparison possible (see "Smaller notes").
- **Per-merchant clients are cheap.** With a mock transport, building a
  client took about 40 microseconds, its first call about 0.4 ms (resolving
  the declaration) and later calls about 0.12 ms. Network time dwarfs this.
- **Honest docs.** The README has a "When to use something else" table, and
  `docs/architecture.md:86-95` lists known limitations plainly. That candour
  is rare and makes the review easier to trust.

## Improvements, by priority

Priorities used: **blocks adoption**, **needed at scale**, **nice to have**.

### 1. A deadline can be outrun by a slow response

- **Problem.** `deadline=` is documented as limiting "the whole call, retries
  and waits included" (`docs/guides/reliability.md:7`). In practice it only
  shortens each attempt's timeout. HTTPX applies a timeout to each network
  read, not to the whole response, so a server that keeps sending a little
  at a time is never cut off.
- **Where it shows up.** Exports and large list pages from a struggling
  region. A worker with a 10-second budget can hang for minutes, holding a
  connection and a task slot while its caller has already given up.
- **Evidence.** `src/endpoint/engine/hops.py:236-255` (`limit_timeout`) says
  so in its own notes: "a response trickling in steadily may outlast the
  deadline". Test: a mock endpoint sent a 189-byte body one byte every 0.05 s.
  With `deadline=1.0, timeout=0.5` the call **returned successfully after
  10.0 s**. Same result with `AsyncClient`, `Client`, and
  `RequestOptions(deadline=1.0)`.
- **Kind.** A bug against the documented contract. The code comment knows;
  the user docs do not.
- **Impact at scale.** Time limits are what stop one slow dependency from
  taking down everything upstream. If they leak, thread pools and event
  loops fill with stuck calls during exactly the incidents they exist for.
- **What Endpoint should support.** A deadline that ends the call when the
  clock runs out, whatever the server is doing, with
  `DeadlineExceededError` raised as now. If one mode cannot promise that
  yet, the docs should say so in plain words until it can.
- **Priority.** Blocks adoption.
- **Belongs in.** Core.

### 2. Hooks cannot see failures, or which operation ran

- **Problem.** `on_request` fires before each attempt. `on_response` fires
  only when a response arrives. When the transport fails (a timeout, a reset
  connection, a DNS error) nothing reports it, because the engine logs at
  `DEBUG` and re-raises (`src/endpoint/engine/hops.py:121-125`). Neither hook
  receives the operation's name, its path template, the attempt number, or
  anything that ties several attempts to one call. `Request` holds only the
  method, filled URL, headers, body and timeout
  (`src/endpoint/messages/request.py:72-80`).
- **Where it shows up.** The on-call dashboard: error rate and latency per
  operation, timeouts per region, retries per call, a trace span per call
  with child spans per attempt, and `traceparent` on every request.
- **Evidence.**
  - A dropped connection, three attempts: `on_request` called 3 times,
    `on_response` 0 times.
  - `503, 503, 200`: both hooks called 3 times, with no way to tell these were
    one call or which attempt was which.
  - Workaround: a transport that wraps `AsyncHTTPXTransport` saw all attempts
    and their errors. It still could not label them, since the request has no
    operation. Labelling by URL gives one series per shipment ID.
  - The information exists: `endpoint.testing` builds `OperationInfo` with a
    name such as `shipments.retrieve` and a template such as
    `/shipments/{shipment_id}` (`src/endpoint/testing/operation_info.py:11-19`).
    It just never reaches a call.
  - `on_request` also cannot add a header such as `traceparent`, by design
    (`docs/observers.md`, "The request it receives ... cannot be changed").
- **Kind.** Incomplete.
- **Impact at scale.** Without per-operation failure metrics, the first sign
  of trouble is a customer ticket. Every team adopting Endpoint would build
  the same wrapping transport, each slightly differently.
- **What Endpoint should support.** A small, read-only call context handed to
  the hooks, and a report of each attempt's outcome, failures included.
  Something like:

  ```python
  def record(event: AttemptEvent) -> None:
      # event.operation    "shipments.retrieve"
      # event.template     "/shipments/{shipment_id}"
      # event.call_id      the same for every attempt of one call
      # event.attempt      1, 2, 3 ...
      # event.status       200, or None when no response came
      # event.error        TransportError, EndpointTimeoutError, or None
      # event.elapsed      seconds for this attempt
      metrics.observe(event)

  Corvid(on_attempt=record)
  ```

  And one sanctioned way to add a header to every outgoing request
  (tracing propagation) that stays inside the credential rules. Endpoint
  should not depend on OpenTelemetry. An `endpoint.ext.otel` extension, or a
  short recipe in the docs, can turn these events into spans.
- **Priority.** Blocks adoption.
- **Belongs in.** Core for the context and events. An extension or the
  developer for OpenTelemetry.

### 3. No published release, and no compatibility promise in force

- **Problem.** The package is `0.1.0` with the classifier
  `Development Status :: 2 - Pre-Alpha` (`pyproject.toml:3,20`). The README
  says "Not published" and the public surface is not stable
  (`README.md:7,79`). The versioning policy is "Proposed policy. It takes
  effect when the owner approves a release" (`docs/compatibility.md:3`).
- **Where it shows up.** The official SDK's `pyproject.toml` needs a
  dependency line such as `endpoint>=0.4,<0.5`. Today there is nothing to
  write there.
- **Evidence.** The files above. The recent move from four component classes
  to one (task 022, removing `Namespace` and `@namespace`) is the kind of
  change that is right before 1.0 and painful after an SDK has shipped on it.
- **Kind.** Incomplete (release process, not code).
- **Impact at scale.** An SDK installed by thousands of customers inherits
  every breaking change in its foundation. The team must know how often that
  can happen and how much warning they get.
- **What Endpoint should support.** A release on PyPI, the policy in
  `docs/compatibility.md` switched on, and a changelog that names each
  breaking change with its migration (the existing `CHANGELOG.md` is already
  close to this).
- **Priority.** Blocks adoption.
- **Belongs in.** The project itself.

### 4. No place to wait before a request is sent

- **Problem.** Both hooks are plain functions and must not block or await.
  A client refuses an `async def` observer at construction
  (`src/endpoint/clients/checks.py:100-118`). `RateLimitTracker` reports a
  budget but cannot act on it, and the docs list "No proactive throttling" as
  a known limitation (`docs/architecture.md:95`).
- **Where it shows up.** Platform partners fan out across thousands of
  merchants. Without pacing, a burst hits the limit, most requests come back
  `429`, and the retries add more load to a busy API.
- **Evidence.** 150 concurrent `GET`s against a mock allowing 50 a second:
  **97 answered `429`**, all eventually succeeded. With a short wrapping
  transport that spaced requests to 45 a second: **0 answered `429`**, same
  total time on this machine. The workaround works, but it sits outside
  Endpoint's deadline. Time spent waiting inside the transport is not
  checked against the call's deadline, because `limit_timeout` runs before
  `send` (`src/endpoint/engine/hops.py:111`).
- **Kind.** Missing (and stated as such).
- **Impact at scale.** Rate limits are the most common reason large API
  clients misbehave. Pushing each SDK to invent its own admission step means
  each one gets the deadline interaction wrong in its own way.
- **What Endpoint should support.** One step before sending that may wait,
  awaited on an `AsyncClient`, counted against the deadline, and able to
  refuse the call. Endpoint does not need to ship rate-limit algorithms. A
  simple limiter could live in an extension.

  ```python
  async def admit(call: CallContext) -> None:
      await limiter.acquire(key=call.headers.get("Corvid-Account"))

  AsyncCorvid(before_send=admit)
  ```

- **Priority.** Needed at scale.
- **Belongs in.** Core for the step. An extension or the developer for the
  limiter.

### 5. Credentials can only be renewed after the API refuses them

- **Problem.** `Auth.apply` runs synchronously and "must not do I/O"
  (`docs/guides/authentication.md:23-24`, `docs/guides/extending.md:35`). The
  only place I/O is allowed is `refresh`, which runs after a `401`. A
  credential that knows it expires in 30 seconds cannot fetch a new one
  first.
- **Where it shows up.** OAuth client credentials with 60-minute tokens, on
  every process, every hour. Also the very first call: the port had no token
  until the API refused a request.
- **Evidence.** First call: one `401` before any work. Token expiry with 40
  calls in flight: **all 40 were refused once**, one renewal, then all 40
  resent and succeeded. Renewal itself is well built; the cost is the
  refused round trip. A side task that renews on a timer avoids it, but the
  SDK must then own that task's lifetime and its event loop.
- **Kind.** Incomplete.
- **Impact at scale.** A latency spike and a wave of `401`s across the fleet
  at every expiry. Many APIs count failed authentications toward abuse
  detection, and some lock accounts.
- **What Endpoint should support.** Let a credential say it is about to
  expire, and renew it before signing, under the same lock `refresh` uses
  today. Improvement 4's step would also serve here.
- **Priority.** Needed at scale.
- **Belongs in.** Core.

### 6. Large request bodies must be held in memory

- **Problem.** A body that is not multipart must already be `bytes`
  (`src/endpoint/engine/bodies.py:55`). Anything else goes to a codec, and
  there is none for a file or an iterator. Multipart bodies are also built in
  memory, which the docs already state (`docs/architecture.md:94`).
- **Where it shows up.** Bulk imports of up to 2 GB of NDJSON, uploaded with
  `PUT`.
- **Evidence.** Passing an open file, or an async generator of chunks, as an
  `application/x-ndjson` body raised `RequestEncodingError: no codec writes
  application/x-ndjson; pass the body as bytes`. Passing 5 MB of `bytes`
  worked. Downloads are fine: `Stream` and `AsyncStream` already read
  responses in chunks.
- **Kind.** Missing.
- **Impact at scale.** A 2 GB upload needs 2 GB of memory per concurrent
  upload. The documented escape is "a presigned URL and `httpx2`", which
  means leaving Endpoint, and its credentials, retries and errors, for the
  calls that matter most.
- **What Endpoint should support.** A file or a chunk iterator as a request
  body, sent without loading it whole. The existing rule already covers
  retries: a body that can be read only once is never resent.

  ```python
  @operation.put("/imports/{import_id}/data")
  def upload(self, import_id: str,
             body: Annotated[BinaryIO, Body(media_type="application/x-ndjson")]) -> Import: ...
  ```

- **Priority.** Needed at scale.
- **Belongs in.** Core.

### 7. Sharing a connection pool across many clients is a trap

- **Problem.** "Closing a client closes its transport"
  (`docs/guides/clients.md:82`). Sharing one pool across clients works only
  when the `httpx2` session is passed in, as `HTTPXTransport(session)`. If a
  developer shares a transport Endpoint created, closing any one client
  closes it for all. The docs do not describe the many-clients pattern, and
  say nothing about whether one blocking `Client` may be shared across
  threads.
- **Where it shows up.** One client per merchant, all sharing a pool, with
  merchants added and removed as they connect.
- **Evidence.** Two clients given one `AsyncHTTPXTransport()`: after
  `a.close()`, a call on `b` raised `ConfigurationError: the transport's
  HTTPX client is closed`. A quick check of 30 fresh blocking clients each
  hit by 16 threads at once found no errors, which does not prove thread
  safety. `BUG-0191` in `issues/open.md` reports a thread problem over HTTP/2.
- **Kind.** Undocumented.
- **Impact at scale.** A merchant disconnecting takes down every other
  merchant's calls in that process.
- **What Endpoint should support.** A short section in the clients guide:
  one pool, many clients, the right way to close, and a clear statement of
  what is safe across threads and tasks.
- **Priority.** Nice to have (documentation).
- **Belongs in.** Core docs.

### Smaller notes

These did not earn a section, but a team would raise them:

- **Spec drift.** With a spec of 380 operations, the team would want a test
  that fails when Endpoint's declarations and the spec disagree.
  `list_operations` already returns name, method and path template, so this
  is about 20 lines today. A recipe in `docs/guides/testing.md` would help
  every API that publishes a spec.
- **Two trees.** Serving both modes means two sets of declarations, or
  running `endpoint.twin` in CI. It works, and the reasons are well argued in
  `docs/execution.md`, but it is one more generated artefact to review.
- **Thread and task safety of observers** is the SDK's job, and the docs say
  so. Fine as is.

## Why developers might choose something else

Checked on 2026-12-25 against each project's own docs.

| Alternative | Why a team would pick it over Endpoint | When Endpoint is the better choice |
|---|---|---|
| **Plain `httpx2`** (Pydantic's maintained continuation of HTTPX, 2.18.2 released 2026-12-23) | Nothing to learn, total control, every option of the pool and transport in reach. Fine for a handful of calls | Beyond a few dozen operations, Endpoint's safe retries, credential rules, pagination and test kit are a lot to rebuild |
| **`aiohttp`** | Async only and widely deployed. Has client middlewares and `TraceConfig` signals for tracing. Connection limits are explicit (100 by default) | Endpoint gives typed declarations, both modes, and retry and idempotency rules that `aiohttp` leaves to you. Its docs describe retries as something you build with middleware |
| **OpenAPI Generator** (`python` generator) | Free, many languages from one spec, async via the `asyncio`, `httpx` or `httpx2` library option | Its docs list OAuth2 client credentials and multiple servers as unsupported, and do not mention retries or pagination. Endpoint covers all of these |
| **`openapi-python-client`** (0.30.0, 2026-11-07, now on `httpx2`) | Generates typed clients from a spec with little setup | Endpoint when the spec is thin or wrong, or the team wants hand-written ergonomics |
| **Speakeasy** | Generated sync and async methods, Pydantic models, retries with `Retry-After` and idempotency-key reuse, pagination, hooks whose context carries the **operation ID**, async hooks for token fetches and telemetry. These are exactly Improvements 2, 4 and 5 | No spec, or a spec too poor to fix. A team that does not want a paid vendor in its release path |
| **Stainless** | Hundreds of companies use it to generate SDKs from a spec, with configured pagination, retries (including an `X-Should-Retry` header) and auth. Anthropic acquired it in May 2026; its public page does not say what that means for outside customers | Same as Speakeasy |
| **In-house client** | Tailored to one API, owned end to end, no outside roadmap | When the team would otherwise rebuild what Endpoint already has. In this review, Endpoint's retry and credential rules were more careful than a typical in-house client's |

The fair summary, which Endpoint's own README already makes: **if an API has
a usable OpenAPI spec, generate the SDK.** Corvid has one, so a generator is
the default and Endpoint would need to beat it on quality, not just
coverage. Endpoint's real market is the large number of APIs with no spec or
a bad one, and SDK authors who want to keep writing their client by hand.

## What Endpoint should leave out

Saying no keeps Endpoint shared infrastructure rather than a framework shaped
around one API.

- **Code generation from OpenAPI.** Generators do it well, and Endpoint's
  stated niche is APIs without a usable spec. A drift-check recipe is enough.
- **Full HTTP caching (RFC 9111).** Revalidation only is a sound line. The
  docs already point to `hishel`.
- **Rate-limit and circuit-breaker algorithms in the core.** Limits differ by
  API (per account, per route, per cost unit), and cross-process limits need
  shared storage such as Redis. Endpoint should give the step (Improvement 4)
  and let an extension or the SDK choose the algorithm.
- **Region failover.** Which region may serve which customer is a legal and
  business rule, not an HTTP one. One client per region, as today, is right.
- **A dependency on OpenTelemetry.** Give the context and the events
  (Improvement 2). Spans belong in an extension.
- **A general middleware chain.** The fixed places for auth, retries, cache
  and hooks are a strength: "there is no middleware order to get wrong"
  (`docs/observers.md`). Each improvement above adds one narrow, named seam,
  not an open pipeline.
- **Webhooks and websockets in the core.** Already planned as
  `endpoint.ext.webhook` and `endpoint.ext.websocket`, which is the right
  place.

## Recommended order of work

1. **Make the deadline a hard limit** (Improvement 1). It is a correctness
   bug against the docs, and everything else assumes time limits hold.
2. **Give hooks the call context and every attempt's outcome**
   (Improvement 2). This is what lets a team run Endpoint in production.
3. **Add one awaitable step before sending** (Improvement 4), then use it, or
   the same lock, for **early credential renewal** (Improvement 5). Designing
   them together avoids two seams that do almost the same thing.
4. **Accept streamed request bodies** (Improvement 6).
5. **Document sharing a pool and thread safety** (Improvement 7) and add the
   spec drift recipe. Small, and best written once the steps above settle.
6. **Publish a release with the compatibility policy in force**
   (Improvement 3). Last in order, because the changes above may touch the
   public interface, but it is the one that turns "not today" into "yes".
