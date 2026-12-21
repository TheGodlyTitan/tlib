# Endpoint — Example-Driven Development Roadmap

## 1. Purpose

This roadmap establishes an iterative, example-driven development and
self-improvement process for Endpoint.

Rather than implementing the entire framework upfront, Endpoint should
be developed through a progressively expanding collection of API
implementations.

Each example should:

- Exercise existing Endpoint infrastructure.
- Expose architectural limitations.
- Identify missing functionality.
- Introduce new implementation requirements.
- Challenge existing abstractions.
- Improve the developer experience.
- Contribute reusable infrastructure to Endpoint.
- Provide regression coverage for future improvements.

The objective is not to develop a collection of independent API clients.
The objective is to use these clients to continuously improve Endpoint
as a general-purpose API infrastructure library.

> Examples drive requirements. Requirements drive implementations.
> Implementations improve Endpoint. Improved Endpoint enables better
> examples.

---

## 2. Agent Responsibilities

The development agent is responsible for continuously evaluating and
improving Endpoint through the implementation of each reference API.

For each example, the agent must:

1. Research and understand the API.
2. Identify its architectural characteristics.
3. Establish the intended developer experience.
4. Evaluate the existing Endpoint infrastructure.
5. Identify missing, inadequate, or unnecessarily complex functionality.
6. Propose architectural improvements.
7. Implement approved improvements.
8. Implement the example using Endpoint.
9. Verify all existing examples.
10. Conduct a retrospective.
11. Carry unresolved requirements and improvements into subsequent phases.

The agent should not treat the existing architecture as immutable.

Existing implementations, abstractions, conventions, and public
interfaces may be challenged when an example demonstrates that a
different approach would improve Endpoint as a whole.

However, architectural changes must be deliberate, justified, documented,
and verified against existing implementations.

---

## 3. Development Principles

### 3.1 Example-Driven Development

Every infrastructure implementation should originate from an identifiable
API use case, an established architectural requirement, or a demonstrated
limitation.

Avoid implementing speculative functionality without a meaningful reason.

### 3.2 API Agnosticism

Endpoint must remain independent of the APIs that consume it.

Service-specific behavior belongs within the corresponding example or
API implementation.

Reusable mechanisms belong within Endpoint.

### 3.3 Progressive Generalization

Do not immediately generalize every pattern discovered in an example.

First determine:

- Whether the pattern is specific to the API.
- Whether the existing infrastructure can support it.
- Whether similar requirements exist across other APIs.
- Whether a new abstraction would meaningfully improve implementation.

Generalize functionality when there is sufficient evidence that it is
reusable.

### 3.4 Continuous Refactoring

The agent must continuously evaluate existing implementations.

Refactoring should occur when:

- Responsibilities become unclear.
- Infrastructure is duplicated.
- Public interfaces become unnecessarily complex.
- Components become tightly coupled.
- An abstraction prevents a legitimate API use case.
- A more consistent implementation becomes apparent.

Refactoring is a normal part of the development lifecycle, not a separate
activity reserved for the end of the project.

### 3.5 Regression Preservation

Every implemented example becomes part of Endpoint's regression coverage.

Changes to Endpoint must be evaluated against all previously implemented
examples.

An improvement to one example must not silently degrade another.

Intentional breaking changes must be documented, justified, and accompanied
by updates to affected examples.

### 3.6 Developer Experience

Endpoint should reduce the amount of code required to implement an API
without sacrificing:

- Explicitness.
- Type safety.
- Extensibility.
- Predictable behavior.
- Debuggability.
- Testability.

The agent should evaluate how developers use Endpoint, not only whether
its internal implementation works.

### 3.7 Deterministic Verification

Verification should be automated wherever practical.

Use:

- Unit tests.
- Contract tests.
- Mock transports.
- Captured API fixtures.
- Static type checking.
- Integration tests.
- Reusable validation scripts.

Avoid repeatedly performing manually executable verification through
agent reasoning.

Live API requests should be optional integration checks rather than
mandatory dependencies of the core test suite.

---

## 4. Self-Improvement Lifecycle

Each example follows the same iterative development lifecycle.

```text
API Research
    |
    v
Example Specification
    |
    v
Implementation Sketch
    |
    v
Infrastructure Assessment
    |
    v
Gap Analysis
    |
    v
Improvement Proposals
    |
    v
Endpoint Implementation
    |
    v
Example Implementation
    |
    v
Verification
    |
    v
Retrospective
    |
    v
Refinement
    |
    v
Next Example
```

### 4.1 API Research

Review the API's official documentation and determine:

- Available endpoints.
- Resource hierarchy.
- Authentication requirements.
- Request formats.
- Response formats.
- Pagination mechanisms.
- Error contracts.
- Rate limits.
- Versioning conventions.
- Special execution requirements.

Identify the characteristics that make this API valuable as an Endpoint
reference implementation.

Do not assume that every API follows conventional REST patterns.

### 4.2 Example Specification

Create an `example.md` document describing:

- API purpose.
- Host and base URLs.
- Namespaces.
- Resources.
- Operations.
- Models.
- Authentication.
- Request and response contracts.
- Expected usage.
- Infrastructure concepts being explored.

The specification should describe the API independently from Endpoint's
current implementation limitations.

### 4.3 Implementation Sketch

Create a hypothetical implementation of the API using the preferred
Endpoint developer experience.

The sketch may reference functionality that does not yet exist.

Explore:

- Client declarations.
- Namespace mounting.
- Resource mounting.
- Declarative operations.
- Imperative operations.
- Parameter binding.
- Model attachments.
- Configuration.
- Authentication.
- Error handling.
- Specialized behavior.

Keep sketches concise.

Development comments should identify distinct implementation concepts,
requirements, or architectural questions rather than explain ordinary
Python syntax.

### 4.4 Infrastructure Assessment

Compare the implementation sketch against the existing Endpoint
codebase.

Classify each requirement as:

| Classification | Description |
| --- | --- |
| Supported | Existing infrastructure adequately supports the requirement. |
| Partially Supported | Infrastructure exists but requires an improvement. |
| Unsupported | New infrastructure is required. |
| API-Specific | Functionality belongs within the example implementation. |
| Redundant | The requirement duplicates existing infrastructure. |
| Architectural Conflict | Existing architecture prevents or complicates implementation. |

Do not automatically introduce new components when existing components
can be improved.

### 4.5 Gap Analysis

Identify infrastructure gaps and architectural opportunities.

For each gap, determine:

- What functionality is missing.
- Why it is required.
- Which example exposed the requirement.
- Which components are affected.
- Whether other examples would benefit.
- Whether an existing abstraction can be reused.
- Whether a new abstraction is justified.
- What compatibility implications exist.

Prioritize improvements according to their impact on Endpoint as a whole.

### 4.6 Improvement Proposals

Create individual proposals for substantial infrastructure improvements.

Each proposal should isolate a single architectural improvement or a
closely related group of changes.

A proposal should contain:

- Problem statement.
- Existing behavior.
- Proposed behavior.
- Architectural responsibilities.
- Public interface changes.
- Implementation options.
- Recommended implementation.
- Compatibility implications.
- Testing strategy.
- Acceptance criteria.

Material architectural decisions, breaking public API changes, and new
mandatory dependencies should be presented for owner approval.

Routine implementation work and internal improvements within approved
architectural boundaries may proceed without additional approval.

### 4.7 Endpoint Implementation

Implement the required infrastructure within Endpoint.

The agent must:

- Reuse existing functionality where appropriate.
- Maintain clear component responsibilities.
- Avoid service-specific dependencies.
- Implement relevant tests.
- Document public interfaces.
- Verify compatibility with existing examples.

Infrastructure should be implemented as a reusable capability rather
than a solution restricted to the current example.

### 4.8 Example Implementation

Convert the example sketch into a working implementation.

The example should consume Endpoint through its public interfaces.

Avoid:

- Accessing private framework internals.
- Duplicating Endpoint infrastructure.
- Introducing unapproved workarounds.
- Reimplementing generic request execution.
- Coupling the example to a specific transport implementation without
  a demonstrated requirement.

If the example requires a workaround, determine whether the workaround
represents an API-specific requirement or another infrastructure gap.

Return to the gap analysis stage when necessary.

### 4.9 Verification

Verify:

- Newly implemented Endpoint components.
- Current example behavior.
- Previously implemented examples.
- Public interface compatibility.
- Model adapter behavior.
- Type safety.
- Error handling.
- Resource ownership and cleanup.
- Relevant execution policies.

Use deterministic fixtures for regular verification.

Where appropriate, perform limited live integration checks while
respecting authentication requirements, service terms, and rate limits.

Never use live transactional credentials for test operations.

### 4.10 Retrospective

After completing an example, create a `retrospective.md` document.

Evaluate:

- What worked well.
- What infrastructure was reused.
- What infrastructure was introduced.
- What infrastructure was improved.
- Which abstractions proved inadequate.
- Which developer interfaces were unnecessarily complex.
- Which assumptions were incorrect.
- Which implementation decisions should be reconsidered.
- Which requirements remain unresolved.
- What the next example should investigate.

The retrospective should produce actionable improvements rather than
only summarize completed work.

### 4.11 Refinement

Implement or schedule improvements identified during the retrospective.

Classify retrospective findings as:

- Immediate correction.
- Internal refactoring.
- Public interface improvement.
- New infrastructure requirement.
- Deferred capability.
- Rejected proposal.

Record the reasoning and disposition of each finding.

Do not begin major new infrastructure work merely because it was
identified in a retrospective. Evaluate its priority against the
remaining roadmap and obtain owner approval where required.

### 4.12 Progression

Proceed to the next example when the current phase's acceptance
criteria are satisfied.

The roadmap may be reordered when an architectural dependency,
implementation limitation, or discovered requirement warrants doing so.

---

## 5. Repository Organization

```text
endpoint/
├── pyproject.toml
├── README.md               # Project About
├── src/                    # Source Code
│   └── endpoint/               
├── docs/                   # Source Documentation
│   ├── architecture/
│   ├── specifications/
│   └── guides/
├── examples/               # API Wrapper Examples - Example Driven Development
│   ├── minecraft/
│   ├── jsonplaceholder/
│   ├── pokemon/
│   ├── congress/
│   ├── github/
│   ├── open_meteo/
│   ├── nws/
│   ├── fred/
│   ├── stripe/
│   └── httpbin/
├── development/            # Development Documents
│   ├── roadmap.md          # Development Roadmap
|   ├── issues.md           # Recorded Issues
│   ├── progress.md         # Progress Tracker
│   ├── backlog.md          # Task Backlog
│   └── proposals/          # Improvement Proposals
│       ├── 001-component-binding/
│       ├── 002-model-adapters/
│       ├── 003-pagination/
│       └── ...
└── tests/
    ├── unit/
    ├── contract/
    └── integration/
```

This structure represents proposed responsibilities rather than a
requirement to create every directory before it is needed.

### 5.1 Example Directory

Each example should have a dedicated directory.

```text
examples/congress/
├── __init__.py
├── example.md
├── notes.md
├── retrospective.md
├── client.py
├── models.py
├── exceptions.py
├── namespaces/
├── resources/
└── fixtures/
```

The internal structure may vary according to the complexity of the API.

Small examples should not be forced into unnecessarily fragmented
package structures.

### 5.2 Development Proposals

Substantial improvements should have a dedicated proposal directory.

```text
development/proposals/001-component-binding/
├── notes.md
├── proposal.md
└── prompt.md
```

| Document | Responsibility |
| --- | --- |
| `notes.md` | Owner ideas, observations, requirements, and unresolved questions. |
| `proposal.md` | Agent-generated architectural design and implementation roadmap. |
| `prompt.md` | Implementation instructions, phased tasks, and verification requirements. |

Preserve the distinction between owner-authored decisions and
agent-generated recommendations.

### 5.3 Project Documentation

The `docs/` directory describes Endpoint itself.

It should contain:

- Established architectural decisions.
- Component responsibilities.
- Public interface specifications.
- Developer guides.
- Extension contracts.
- Project-specific standards.

Proposals represent potential changes. Project documentation represents
the accepted design and current implementation.

Once a proposal has been implemented, update the relevant project
documentation to reflect the resulting architecture.

### 5.4 Progress Tracking

The `progress.md` document should track:

- Active phase.
- Completed phases.
- Current example.
- Implemented infrastructure.
- Accepted proposals.
- Outstanding decisions.
- Verification status.
- Recommended next actions.

### 5.5 Improvement Backlog

The `backlog.md` document should track improvements that are not
immediately implemented.

Each entry should include:

- Identifier.
- Source example.
- Description.
- Affected components.
- Priority.
- Dependencies.
- Proposed implementation phase.
- Current status.

Avoid losing architectural findings between phases.

---

## 6. Reference API Inventory

| Example | API Base URL | Documentation | Access |
| --- | --- | --- | --- |
| Minecraft | `https://api.minecraft.com` (fictional) | Local specification | Mock data |
| JSONPlaceholder | `https://jsonplaceholder.typicode.com` | https://jsonplaceholder.typicode.com/guide/ | Free |
| PokéAPI | `https://pokeapi.co/api/v2` | https://pokeapi.co/docs/v2 | Free |
| Congress.gov | `https://api.congress.gov/v3` | https://api.congress.gov/ | API key |
| GitHub | `https://api.github.com` | https://docs.github.com/en/rest | Public access / token |
| Open-Meteo | `https://api.open-meteo.com/v1` | https://open-meteo.com/en/docs | Non-commercial free tier |
| NWS | `https://api.weather.gov` | https://www.weather.gov/documentation/services-web-api | User-Agent |
| FRED | `https://api.stlouisfed.org/fred` | https://fred.stlouisfed.org/docs/api/fred/ | API key |
| Stripe | `https://api.stripe.com/v1` | https://docs.stripe.com/api | Sandbox credentials |
| HTTPBin | `https://httpbin.org` | https://httpbin.org/ | Public / self-hosted |

Before implementing an external example, verify its current
documentation, authentication requirements, version, and usage
restrictions.

---

## 7. Roadmap Overview

| Phase | Example | Primary Objective |
| --- | --- | --- |
| 01 | Minecraft | Architectural foundation |
| 02 | JSONPlaceholder | Minimum viable execution infrastructure |
| 03 | PokéAPI | Model adapter architecture |
| 04 | Congress.gov | Component composition and path binding |
| 05 | GitHub | Production API patterns |
| 06 | Open-Meteo | Advanced request modelling |
| 07 | NWS / FRED | Alternative response formats and codecs |
| 08 | Stripe Sandbox | Authentication, reliability, and transactions |
| 09 | HTTPBin | Infrastructure verification and consolidation |
| 10 | Release preparation | Public API stabilization |

These phases describe the primary development focus of each example.

Capabilities may be introduced earlier when required by an existing
implementation.

HTTPBin and local mock transports should be used throughout development,
rather than waiting until the infrastructure consolidation phase.

---

## 8. Phase 01 — Minecraft

### Objective

Establish Endpoint's intended architecture and developer experience
through a controlled fictional API.

### API Characteristics

- Versioned namespaces.
- Nested resources.
- CRUD operations.
- Action operations.
- Static and dynamic path parameters.
- Request and response models.
- Structured errors.
- Cursor-based pagination.
- Binary downloads.
- Multipart uploads.

### Example Development

Develop architectural sketches for:

```text
Minecraft (Client)
├── Servers (Namespace)
│   ├── Worlds (Resource)
│   ├── Players (Resource)
│   ├── Settings (Resource)
│   ├── Statistics (Resource)
│   ├── Logs (Resource)
│   └── Icon (Resource)
├── Accounts (Namespace)
├── Players (Namespace)
└── Catalog (Namespace)
```

Explore alternative public interfaces before committing to their
implementation.

### Infrastructure Requirements

- Client abstraction.
- Namespace abstraction.
- Resource abstraction.
- Operation abstraction.
- Shared component responsibilities.
- Component mounting.
- Generic model attachment.
- Declarative operations.
- Imperative operations.
- Native exception hierarchy.
- Path binding.
- Configuration inheritance.

### Improvement Focus

Establish the initial architectural proposal and identify unresolved
design decisions.

Avoid implementing the complete infrastructure solely around the
fictional API.

### Expected Outcome

A comprehensive collection of architectural sketches and mock
fixtures that describe Endpoint's intended developer experience.

### Acceptance Criteria

- [ ] Example API specification completed.
- [ ] Client, namespace, and resource sketches completed.
- [ ] Representative operations defined.
- [ ] Mock request and response data available.
- [ ] Architectural responsibilities documented.
- [ ] Core unresolved decisions recorded.
- [ ] Initial infrastructure proposals created.

---

## 9. Phase 02 — JSONPlaceholder

**Status:** Example implemented; owner review pending. The imperative
execution criterion remains open: the current public API uses declarative
operations, and the example has not established a need for a new execution
interface. See `ISSUES.md`.

### Objective

Convert Endpoint's architectural sketches into a minimum viable,
working API client framework.

### API Characteristics

- Simple REST endpoints.
- CRUD operations.
- JSON request and response bodies.
- Nested resource paths.
- Filtering.
- No authentication.
- Simulated write operations.

### Example Development

```python
api.posts.list()
api.posts.retrieve(1)
api.posts.create(body=CreatePost(...))
api.posts.update(1, body=UpdatePost(...))
api.posts.delete(1)
```

### New Infrastructure

- HTTP transport abstraction.
- Initial transport implementation.
- Request builder.
- Response processor.
- Operation execution engine.
- Declarative argument binding.
- Imperative execution.
- JSON serialization.
- Native HTTP exceptions.
- Client initialization and cleanup.
- Mock transport.

### Existing Infrastructure Improvements

Evaluate the initial Minecraft sketches against the working execution
implementation.

Simplify or revise abstractions that prove unnecessarily complex.

### Regression Development

Implement representative Minecraft operations using its existing mock
fixtures.

### Expected Outcome

A functional Endpoint foundation capable of performing real HTTP
requests and processing JSON responses.

### Acceptance Criteria

- [x] JSONPlaceholder client implemented.
- [x] Basic HTTP methods supported.
- [x] Declarative operations executable.
- [ ] Imperative operations executable.
- [x] Request and response handling verified.
- [x] Native exceptions verified.
- [x] Mock transport available.
- [x] Representative Minecraft operations executable.

---

## 10. Phase 03 — PokéAPI

### Objective

Develop and validate Endpoint's model-agnostic architecture.

### API Characteristics

- Complex nested objects.
- Interconnected entities.
- Resource references.
- Paginated collections.
- Deeply structured responses.
- Optional and heterogeneous fields.

### Example Development

```python
api.pokemon.retrieve("pikachu")
api.species.retrieve("pikachu")
api.abilities.retrieve(9)
api.moves.retrieve("thunderbolt")
```

### New Infrastructure

- Model adapter protocol.
- Model adapter registry.
- Model resolution.
- Pydantic adapter.
- msgspec adapter.
- Dataclass adapter.
- TypedDict adapter.
- Native type adapter.
- Generic model support.
- Nested model support.
- Optional and union type handling.
- Model serialization capabilities.

### Existing Infrastructure Improvements

- Separate model validation from response decoding.
- Distinguish domain models from response envelopes.
- Improve model error mapping.
- Support operations without model attachments.
- Eliminate dependencies on a single modelling system.

### Validation Requirements

Model systems must not be presented as having identical capabilities.

Dataclasses and TypedDicts do not provide native runtime type validation.

Adapter behavior and validation guarantees must be explicit.

### Regression Development

Reimplement selected fixtures from earlier examples using different
supported modelling systems.

### Expected Outcome

Endpoint supports multiple independently selectable model systems
through a consistent adapter interface.

### Acceptance Criteria

- [ ] PokéAPI client implemented.
- [ ] Model adapter protocol established.
- [ ] All required model systems supported.
- [ ] Nested and generic model types verified.
- [ ] Mixed-model operations supported.
- [ ] Optional dependencies verified.
- [ ] Validation guarantees documented.
- [ ] Previous examples remain functional.
- [ ] Retrospective completed.

---

## 11. Phase 04 — Congress.gov

### Objective

Validate and improve Endpoint's composition, mounting, parameter
binding, and pagination architecture.

### API Characteristics

- Versioned API paths.
- API-key authentication.
- Multiple namespace mounts.
- Parameterized resources.
- Reusable namespace definitions.
- Named response envelopes.
- Offset-based pagination.
- Continuation links.

### Example Development

```python
api.bills.list()

api.house_bills.list()

api.house_bills.retrieve(1)

api.bills.bind(
    congress=119,
    bill_type="hr",
    bill_number=1,
).actions.list()
```

### New Infrastructure

- Namespace mount declarations.
- Resource mount declarations.
- Shared path-template abstraction.
- Static path binding.
- Dynamic path binding.
- Partial parameter resolution.
- Bound component contexts.
- API-key authentication strategies.
- Client-level query defaults.
- Offset pagination.
- Response-link pagination.

### Existing Infrastructure Improvements

Evaluate the original component and resource architecture.

Improve:

- Component instantiation.
- Descriptor behavior and static typing.
- Parameter resolution.
- Context inheritance.
- Component reuse.
- Model envelope handling.
- Configuration precedence.

### Architectural Questions

- Should component declarations use decorators or descriptors?
- How should inherited path parameters affect operation signatures?
- How should static and dynamic bindings interact?
- How should conflicting bindings be resolved?
- How should multiple mounts of the same component remain isolated?

### Regression Development

Apply improved mounting and binding mechanisms to the Minecraft example.

Verify that original direct resource operations remain functional.

### Expected Outcome

Endpoint supports reusable component hierarchies and independently
bound namespaces and resources.

### Acceptance Criteria

- [ ] Congress.gov example implemented.
- [ ] Namespace mounts functional.
- [ ] Resource mounts functional.
- [ ] Static and dynamic bindings supported.
- [ ] Partial bindings supported.
- [ ] Binding contexts isolated.
- [ ] API-key authentication supported.
- [ ] Offset and link pagination verified.
- [ ] Minecraft composition updated.
- [ ] Retrospective completed.

---

## 12. Phase 05 — GitHub

### Objective

Exercise Endpoint against a large production API with varied
authentication, configuration, and resource requirements.

### API Characteristics

- Deep resource hierarchies.
- Token authentication.
- Optional authentication.
- Permission-dependent operations.
- Header-based API versioning.
- Header-based pagination.
- Rate-limit metadata.
- Conditional requests.
- Upload endpoints.
- Complex response models.

### Example Development

```python
repo = api.repositories.bind(
    owner="octocat",
    repo="Hello-World",
)

repo.retrieve()
repo.issues.list()
repo.pulls.list()
repo.releases.list()
```

### New Infrastructure

- Bearer-token authentication.
- Optional authentication.
- Authentication scope configuration.
- Header-based configuration.
- Link-header pagination.
- Rate-limit header processing.
- Conditional request support.
- Explicit alternative request origins.
- Asynchronous client execution.

### Existing Infrastructure Improvements

- Authentication resolution and inheritance.
- Configuration precedence.
- Response metadata.
- Pagination strategy abstraction.
- Transport lifecycle.
- Error mapping.
- Sync and async execution consistency.

### Regression Development

Verify authentication and pagination strategies across the Congress.gov
example and other applicable implementations.

### Expected Outcome

Endpoint can represent a complex production API without embedding
service-specific assumptions within the core framework.

### Acceptance Criteria

- [ ] Representative GitHub namespaces implemented.
- [ ] Nested resources supported.
- [ ] Authentication strategies verified.
- [ ] Header-based pagination supported.
- [ ] Rate-limit metadata accessible.
- [ ] Conditional requests supported.
- [ ] Sync and async behavior verified.
- [ ] Previous examples remain functional.
- [ ] Retrospective completed.

---

## 13. Phase 06 — Open-Meteo

### Objective

Improve request modelling and parameter serialization.

### API Characteristics

- Query-heavy operations.
- Structured request parameters.
- Collection-valued parameters.
- Configurable units.
- Date ranges.
- Optional parameters.
- Time-series response data.

### Example Development

```python
api.forecast.retrieve(
    latitude=32.52,
    longitude=-93.75,
    hourly=["temperature_2m", "precipitation"],
    temperature_unit="fahrenheit",
)
```

### New Infrastructure

- Query model attachments.
- Collection serialization.
- Parameter aliases.
- Parameter omission policies.
- Custom parameter encoders.
- Enum serialization.
- Date and datetime serialization.
- Flexible request contracts.
- Explicit request binding metadata.

### Existing Infrastructure Improvements

- Consolidate parameter-binding mechanisms.
- Refine automatic inference.
- Improve `Annotated` parameter metadata.
- Separate model validation from parameter serialization.
- Improve query configuration inheritance.

### Regression Development

Update query-heavy operations across existing examples to use the
improved request-binding infrastructure.

### Expected Outcome

Endpoint can express complex request contracts declaratively without
requiring unnecessary procedural request construction.

### Acceptance Criteria

- [ ] Open-Meteo example implemented.
- [ ] Structured query parameters supported.
- [ ] Collection values serialized correctly.
- [ ] Optional parameter behavior verified.
- [ ] Custom parameter encoders supported.
- [ ] Existing request-binding behavior preserved.
- [ ] Retrospective completed.

---

## 14. Phase 07 — National Weather Service and FRED

### Objective

Develop response processing that is independent of JSON.

### API Characteristics

- Multiple media types.
- XML responses.
- GeoJSON.
- JSON-LD.
- Text responses.
- CSV responses.
- Binary downloads.
- Linked data.
- Conditional caching.

### New Infrastructure

- Codec registry.
- XML codec.
- Text codec.
- Binary response handling.
- CSV processing.
- Content-type resolution.
- Content negotiation.
- Raw response access.
- Conditional caching.
- Streaming response contracts.

### Existing Infrastructure Improvements

- Separate wire-format decoding from model deserialization.
- Improve response contract selection.
- Support dynamically selected response formats.
- Improve cache configuration.
- Improve streaming ownership and cleanup.

### Architectural Requirements

Model adapters must not be responsible for HTTP content negotiation.

Codecs must not be responsible for domain-specific validation.

The response processor coordinates both mechanisms.

### Regression Development

Implement the original Minecraft world download operation using the
expanded binary and streaming infrastructure.

### Expected Outcome

Endpoint supports multiple wire formats without being coupled to a
particular modelling system.

### Acceptance Criteria

- [ ] Representative NWS operations implemented.
- [ ] Representative FRED operations implemented.
- [ ] Codec registry established.
- [ ] Alternative response formats supported.
- [ ] Binary downloads verified.
- [ ] Content negotiation verified.
- [ ] Model adapter boundaries preserved.
- [ ] Previous examples remain functional.
- [ ] Retrospective completed.

---

## 15. Phase 08 — Stripe Sandbox

### Objective

Develop reliable execution mechanisms for authenticated,
state-changing operations.

### API Characteristics

- Stateful mutations.
- Test credentials.
- Idempotency keys.
- Form-encoded requests.
- Cursor-based pagination.
- Structured domain errors.
- Rate limits.
- Retry-sensitive operations.

Only sandbox or test credentials may be used during development.

### Example Development

```python
api.customers.create(
    body=CreateCustomer(...),
    options=RequestOptions(
        idempotency_key="unique-operation-id",
    ),
)
```

### New Infrastructure

- Idempotency policies.
- Form-encoded request bodies.
- Cursor pagination.
- Retry strategies.
- Exponential backoff.
- Retry budgets.
- Replayability checks.
- Structured error specifications.
- Execution lifecycle hooks.

### Existing Infrastructure Improvements

- Distinguish logical operations from transport attempts.
- Refine retry classification.
- Improve authentication application per attempt.
- Improve timeout and deadline handling.
- Improve exception resolution.
- Improve request replayability.
- Improve observability.

### Safety Requirements

- Mutating requests must not be retried indiscriminately.
- Retries must respect idempotency and replayability.
- Credentials must never be committed to examples or fixtures.
- Sandbox operations must remain isolated from live API operations.

### Regression Development

Apply relevant reliability improvements to existing examples without
introducing unnecessary retry behavior.

### Expected Outcome

Endpoint can execute authenticated mutations through explicit,
testable, and reliable execution policies.

### Acceptance Criteria

- [ ] Representative Stripe sandbox operations implemented.
- [ ] Form-encoded requests supported.
- [ ] Idempotency mechanisms verified.
- [ ] Cursor pagination supported.
- [ ] Retry policies verified.
- [ ] Unsafe mutation retries prevented.
- [ ] Structured errors mapped correctly.
- [ ] Previous examples remain functional.
- [ ] Retrospective completed.

---

## 16. Phase 09 — HTTPBin

### Objective

Consolidate and verify Endpoint's HTTP infrastructure independently
from application-specific API behavior.

### Verification Areas

- HTTP methods.
- Request headers.
- Response headers.
- Authentication challenges.
- HTTP status codes.
- Redirects.
- Timeouts.
- Cancellation.
- Compression.
- Binary responses.
- Streaming.
- Multipart requests.
- Empty responses.
- Malformed responses.
- Query encoding.

Use a local HTTPBin instance for integration tests where practical.
Use scripted mock responses for deterministic edge cases.

### New Infrastructure

Only introduce new infrastructure where testing exposes a genuine
missing capability.

### Existing Infrastructure Improvements

- Eliminate duplicated execution logic.
- Standardize exception translation.
- Refine transport contracts.
- Improve diagnostics.
- Improve observability.
- Verify response and connection cleanup.
- Consolidate execution policies.
- Introduce reusable infrastructure contract tests.

### Expected Outcome

A predictable, well-tested, and internally consistent HTTP execution
architecture.

### Acceptance Criteria

- [ ] Transport contract tests completed.
- [ ] Request construction verified.
- [ ] Response processing verified.
- [ ] Timeout behavior verified.
- [ ] Retry behavior verified.
- [ ] Redirect behavior verified.
- [ ] Authentication behavior verified.
- [ ] Error mapping verified.
- [ ] Sync and async parity verified.
- [ ] All example regression tests pass.
- [ ] Retrospective completed.

---

## 17. Phase 10 — Release Preparation

### Objective

Stabilize Endpoint as a distributable Python API infrastructure
library.

### Public Interface Review

Evaluate:

- Client initialization.
- Namespace definitions.
- Resource definitions.
- Component mounting.
- Operation declarations.
- Imperative execution.
- Model attachment.
- Parameter binding.
- Authentication.
- Pagination.
- Error handling.
- Extension interfaces.

Identify inconsistencies between public components.

Remove unnecessary or redundant interfaces before establishing stable
compatibility guarantees.

### Architecture Review

Verify:

- Component responsibility boundaries.
- Dependency direction.
- Separation of concerns.
- Model-library independence.
- Transport independence.
- Configuration resolution.
- Execution consistency.
- Extensibility.

### Documentation

Complete:

- Getting-started guide.
- Architecture documentation.
- Client development guide.
- Namespace and resource guide.
- Operation declaration guide.
- Model adapter guide.
- Authentication guide.
- Pagination guide.
- Error handling guide.
- Testing guide.
- Extension development guide.
- API reference.

### Packaging

Establish:

- Package name and distribution availability.
- Package metadata.
- Supported Python versions.
- Dependency constraints.
- Optional dependency groups.
- Type information.
- License.
- Versioning policy.
- Compatibility policy.
- Release workflow.

### Expected Outcome

A documented, tested, extensible, and distributable implementation of
Endpoint.

### Acceptance Criteria

- [ ] Public interfaces stabilized.
- [ ] Architecture documentation updated.
- [ ] All reference examples verified.
- [ ] All regression tests pass.
- [ ] Extension contracts documented.
- [ ] Supported dependencies verified.
- [ ] Package builds successfully.
- [ ] Installation verified in clean environments.
- [ ] Outstanding architectural limitations documented.
- [ ] Owner approves release.

---

## 18. Infrastructure Progression

| Infrastructure | Primary Introduction | Subsequent Improvement |
| --- | --- | --- |
| Client | Minecraft | JSONPlaceholder, GitHub |
| Namespace | Minecraft | Congress, GitHub |
| Resource | Minecraft | Congress, GitHub |
| Operation | Minecraft | JSONPlaceholder, Open-Meteo |
| Component binding | Minecraft | Congress, GitHub |
| HTTP transport | JSONPlaceholder | GitHub, HTTPBin |
| Execution engine | JSONPlaceholder | Stripe, HTTPBin |
| Request builder | JSONPlaceholder | Open-Meteo, Stripe |
| Response processor | JSONPlaceholder | PokéAPI, NWS, FRED |
| Model adapters | PokéAPI | All subsequent examples |
| Path templates | Congress | GitHub |
| Authentication | Congress | GitHub, Stripe |
| Pagination | Congress | GitHub, Stripe |
| Configuration | Minecraft | Congress, GitHub |
| Async execution | GitHub | All subsequent examples |
| Query serialization | Open-Meteo | All applicable examples |
| Codec registry | NWS / FRED | Stripe, HTTPBin |
| Streaming | NWS / FRED | GitHub, HTTPBin |
| Reliability policies | Execution foundation | Stripe, HTTPBin |
| Error handling | JSONPlaceholder | Stripe, HTTPBin |
| Observability | Execution foundation | Stripe, HTTPBin |
| Testing infrastructure | JSONPlaceholder | Every subsequent example |

---

## 19. Model System Distribution

Use different modelling systems across examples to prevent Endpoint
from becoming implicitly coupled to one validation library.

| Example | Suggested Model System |
| --- | --- |
| Minecraft | Pydantic |
| JSONPlaceholder | Dataclasses |
| PokéAPI | Dataclasses and TypedDict |
| Congress.gov | msgspec |
| GitHub | Pydantic |
| Open-Meteo | Pydantic |
| NWS | TypedDict |
| FRED | msgspec |
| Stripe | msgspec |
| HTTPBin | Native types and TypedDict |

This distribution is provisional.

Individual examples may use multiple model systems where doing so
exercises meaningful adapter behavior.

Do not artificially introduce a modelling dependency into an example
that does not require one.

---

## 20. Cross-Example Improvement Process

An improvement identified by one example should be evaluated against
the entire framework and all existing examples.

```text
Example A
    |
    v
Discover infrastructure limitation
    |
    v
Create improvement proposal
    |
    v
Implement reusable infrastructure
    |
    +-----------------+
    |                 |
    v                 v
Improve Example A    Improve previous examples
    |                 |
    +-----------------+
    |
    v
Verify framework behavior
    |
    v
Apply improved infrastructure to Example B
```

### Illustrative Progression

```text
Minecraft
    Establish proposed component hierarchy.
        |
JSONPlaceholder
    Implement basic request execution.
        |
PokéAPI
    Identify model handling limitations.
    Introduce a reusable model adapter architecture.
        |
Congress.gov
    Identify component composition limitations.
    Introduce reusable mounting and path binding.
        |
GitHub
    Identify configuration and pagination limitations.
    Generalize authentication and pagination strategies.
        |
Open-Meteo
    Identify query serialization limitations.
    Improve request binding.
        |
NWS / FRED
    Identify JSON-specific assumptions.
    Introduce codec abstractions.
        |
Stripe
    Identify reliability and mutation-handling requirements.
    Improve the execution engine.
        |
HTTPBin
    Verify and consolidate the entire infrastructure.
```

The agent must actively revisit previous implementations.

An earlier example is not considered permanently complete simply
because its initial phase has ended.

---

## 21. Improvement Prioritization

Not every discovered improvement should be implemented immediately.

Classify improvements according to their impact.

| Priority | Description |
| --- | --- |
| Critical | Prevents correct execution, creates a security issue, or breaks existing behavior. |
| High | Blocks a legitimate API implementation or introduces substantial duplication. |
| Medium | Improves consistency, extensibility, or the developer experience. |
| Low | Optional enhancement with limited immediate impact. |
| Deferred | Potential future functionality without sufficient current justification. |

The agent should prioritize foundational architectural problems over
cosmetic improvements.

Avoid delaying critical fixes until a later scheduled phase.

---

## 22. Architectural Decision Handling

The agent may independently implement routine improvements that:

- Preserve established public contracts.
- Remain within approved architectural boundaries.
- Improve test coverage.
- Remove internal duplication.
- Correct documented behavior.
- Do not introduce significant dependencies or compatibility changes.

Request an owner decision when an improvement:

- Changes a fundamental abstraction.
- Introduces a breaking public interface change.
- Alters established architectural responsibilities.
- Introduces a new mandatory dependency.
- Changes model validation guarantees.
- Changes security-sensitive default behavior.
- Substantially expands project scope.

Record accepted decisions in the relevant project documentation.

Record rejected or deferred decisions to prevent repeatedly proposing
the same change without new evidence.

---

## 23. Phase Completion Standard

Before progressing to the next phase, the agent must verify:

### Example

- [ ] API contract documented.
- [ ] Intended developer experience established.
- [ ] Representative operations implemented.
- [ ] Models and fixtures available.
- [ ] Usage examples documented.

### Infrastructure

- [ ] Existing capabilities assessed.
- [ ] Missing functionality identified.
- [ ] Required proposals created.
- [ ] Required architectural decisions resolved.
- [ ] Infrastructure improvements implemented.
- [ ] Component responsibilities preserved.

### Verification

- [ ] New implementation tests pass.
- [ ] Relevant contract tests pass.
- [ ] Existing examples remain functional.
- [ ] Static type checks pass where applicable.
- [ ] No unresolved critical regressions.
- [ ] Verification results recorded.

### Self-Improvement

- [ ] Retrospective completed.
- [ ] Architectural limitations documented.
- [ ] Immediate improvements implemented.
- [ ] Deferred improvements added to the backlog.
- [ ] Project documentation updated.
- [ ] Progress tracking updated.
- [ ] Next phase objectives established.

---

## 24. Retrospective Standard

Each example's retrospective should follow a consistent structure.

```markdown
# <Example> — Retrospective

## Summary

What was implemented and what the example demonstrated.

## Infrastructure Reused

Existing Endpoint capabilities successfully used by the example.

## Infrastructure Introduced

New capabilities required by the example.

## Infrastructure Improved

Existing components that were extended or refactored.

## Architectural Findings

Architectural limitations, incorrect assumptions, unclear boundaries,
or opportunities for improvement.

## Developer Experience

Evaluate the clarity, consistency, and complexity of the public
interfaces used to implement the API.

## Regression Findings

Identify effects on previously implemented examples and infrastructure.

## Proposed Improvements

Document potential improvements, their justification, and priority.

## Unresolved Questions

Record decisions or requirements that remain unresolved.

## Next Actions

Identify immediate corrections, deferred work, and requirements to
carry into the next phase.
```

Retrospectives should serve as input to the next development cycle.

---

## 25. Success Criteria

Endpoint is successful when:

- New API clients require minimal infrastructure-specific code.
- Clients, namespaces, resources, and operations have clear responsibilities.
- Different APIs can use the same reusable infrastructure.
- Components can be mounted and bound independently.
- Model systems are interchangeable.
- Declarative operations are concise and predictable.
- Imperative operations remain flexible.
- Transport implementations are replaceable.
- Authentication and pagination strategies are extensible.
- Request and response formats are configurable.
- Execution policies are explicit and reliable.
- API-specific exceptions can extend framework-native errors.
- Previous examples provide meaningful regression coverage.
- The public interface remains consistent as API complexity increases.

Success should be measured by the quality and generality of Endpoint,
not by the number of completed examples.

---

## 26. Agent Directive

Use this roadmap as a continuous development and self-improvement
workflow.

Do not treat each example as an isolated implementation task.

For every example:

1. Understand the API.
2. Design its ideal Endpoint implementation.
3. Evaluate the existing framework.
4. Discover missing functionality.
5. Propose necessary improvements.
6. Improve the framework.
7. Implement the example.
8. Verify existing implementations.
9. Reflect on the resulting architecture.
10. Carry improvements forward.

Continuously challenge existing abstractions when evidence demonstrates
that they are insufficient.

Continuously improve Endpoint's architecture, implementation quality,
developer experience, documentation, and verification infrastructure.

Do not pursue unnecessary complexity merely to satisfy hypothetical
requirements.

The examples are the mechanism through which Endpoint discovers,
validates, and improves its architecture.

**Build examples to improve Endpoint. Improve Endpoint to enable
better examples.**
