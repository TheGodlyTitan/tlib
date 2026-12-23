# 000 — Directory restructure

Status: implemented 2026-12-21, with the default answer to each owner
decision. See "Result" at the end.
Source: review of `src/endpoint/` as it stood in the working tree on
2026-12-21, and the owner's direction that each module hold one class or one
responsibility.

Paths are relative to `endpoint/`. Line numbers are from that snapshot.

## Summary

Split the 24 flat modules into 18 packages, with **one class or one job per
module**. SDK authors keep importing from `endpoint`, and all 88 names stay.

| | Today | Proposed |
|---|---|---|
| Modules holding more than one class | 18 of 24 | 5 of 118, all in `errors/` |
| Largest module | 649 lines | about 240 |
| Time to run `import endpoint` | about 340 ms | about 485 ms |

The layout was built in a scratch copy and tested. All 539 tests pass, and so
do strict `mypy` and `pyright`. It was not applied to the working tree.

One finding should not wait for the rest: **`py.typed` does not exist**, so an
installed Endpoint gives its users no types. That is Phase 1.

## Problem

| # | Finding | Evidence |
|---|---|---|
| 1 | Users get no types. `pyproject.toml` ships `py.typed` and claims `Typing :: Typed`, but the file is missing. `mypy` run against the built wheel reports `import-untyped` and reveals every name as `Any`. | `pyproject.toml:31`, `pyproject.toml:63` |
| 2 | Most modules hold several classes. `client.py` has 3, `operations.py` 5, `adapters.py` 7 and `errors.py` 23. | `src/endpoint/client.py:59`, `:229`, `:367` |
| 3 | `runtime.py` holds three unrelated things: client settings, the building of undeclared calls, and the component base classes. Someone looking for `Namespace` behaviour finds an empty class in `components.py`. | `src/endpoint/runtime.py:73`, `:168`, `:247` |
| 4 | `pipeline.py` mixes work for declared operations with work every call needs. | `src/endpoint/pipeline.py:124`, `:214`, `:389`, `:454` |
| 5 | `runtime`, `pipeline` and `execution` name each other's types in a loop. None can be read or changed alone. | `src/endpoint/execution.py:41`, `src/endpoint/pipeline.py:24`, `src/endpoint/runtime.py:19` |
| 6 | Shared helpers sit in modules named for something else. Five modules import `params.py` only for text encoding, not for markers. The engine imports `auth.py` only to compare origins. | `src/endpoint/codecs.py:19`, `src/endpoint/response.py:17`, `src/endpoint/execution.py:24` |
| 7 | `operations.py` imports the client inside two functions, as if to avoid a cycle. There is none: `client.py` never imports `operations`. | `src/endpoint/operations.py:386`, `:445` |
| 8 | The documented layer order is wrong. It puts clients above declarations; the code does the reverse. | `docs/architecture.md:62`, `src/endpoint/operations.py:386` |

## Existing behavior

All 24 modules sit side by side, so a listing does not show which are extension
points, which are internal, or which depend on which.

These parts are sound and are kept:

- **One import root.** Every Endpoint import in `examples/` comes from
  `endpoint` itself.
- **No runtime import cycles.** The loop in finding 5 exists only in type
  annotations.
- **Optional libraries load late.** `pydantic`, `msgspec` and `httpx` are
  imported only when used.

## Proposed behavior

### The rules

1. **A module holds one class, or one small group of functions doing one job.**
   A constant or type alias lives with the code that owns it.
2. **A package holds one subject.** Its `__init__.py` lists what other packages
   may use, and other packages import only from there.
3. **Blocking and awaited classes get a module each**, named like the classes:
   `client.py` and `async_client.py`.
4. **A module never shares a name with a function its package exports.**
   Otherwise `from .operation import operation` hides the module behind the
   function. This is why `operations/` uses `blocking.py` and `awaited.py`, and
   why `mounts/` is separate from `components/`.
5. **No module is named after a standard-library one**, as the coding standard
   requires. This is why it is `csv_codec.py` and not `csv.py`.

**The one exception is `errors/`.** Its classes are grouped by what failed. Most
are a docstring and no code, and they are read as a hierarchy. Decision 2 below
asks whether to split them too.

### The packages

```text
src/endpoint/
├── __init__.py      the public API: the same 88 names
├── py.typed         NEW
├── errors/          what can go wrong
├── messages/        what is sent and received, and how values become text
│
├── params/          markers: Path, Query, Header, Body
├── adapters/        JSON or plain values to models
├── auth/            credential schemes
├── cache/           stores
├── codecs/          XML, CSV, forms
├── transports/      protocols and HTTPX
├── retry/           when to repeat a call
├── ratelimit/       reading an API's allowance
├── pagination/      walking pages
├── testing/         mock transports (public)
│
├── engine/          one call, from settings to decoded result
├── binding/         a Python signature to an argument plan
├── clients/         Client, AsyncClient
├── components/      Namespace, Resource and their bases
├── mounts/          @namespace, @resource
├── operations/      @operation, @async_operation
└── twin.py          `python -m endpoint.twin`
```

### Where everything goes

Every module is listed. A few families of names are listed as a group.

**`errors/`** — from `errors.py`

| Module | Holds |
|---|---|
| `base.py` | `EndpointError` |
| `configuration.py` | `DefinitionError`, `ConfigurationError` |
| `request.py` | `RequestError`, `RequestValidationError`, `RequestEncodingError` |
| `transport.py` | `TransportError`, `EndpointTimeoutError`, `DeadlineExceededError` |
| `status.py` | `HTTPStatusError` and its nine subclasses |
| `response.py` | `ResponseError`, `ResponseDecodingError`, `ResponseValidationError` |
| `pagination.py` | `PaginationError` |
| `rules.py` | `STATUS_ERRORS`, `ErrorRule`, `response_error`, `status_error` |

**`messages/`**

| Module | Holds | From |
|---|---|---|
| `method.py` | `OpMethod`, `IDEMPOTENT_METHODS` | `request.py` |
| `request.py` | `Request` | `request.py` |
| `options.py` | `RequestOptions` | `request.py` |
| `headers.py` | `Headers`, `merge_headers` | `response.py`, `request.py` |
| `response.py` | `Response`, `EMPTY_STATUSES`, `LINK_PATTERN` | `response.py` |
| `result.py` | `Result` | `response.py` |
| `stream.py` | `Stream` | `streaming.py` |
| `async_stream.py` | `AsyncStream` | `streaming.py` |
| `template.py` | `PathTemplate`, `PARAM_PATTERN`, `BRACED_RUN` | `paths.py` |
| `segments.py` | `encode_segment`, `SEGMENT_SAFE`, `check_fixed` | `paths.py`, `pipeline.py` |
| `query.py` | `QueryStyle`, `encode_query`, `encode_collection`, `flatten_pairs`, `query_scalar` | `params.py` |
| `media.py` | `JSON_MEDIA`, `bare_media` | `params.py` |
| `origins.py` | `same_origin`, `origin_of`, `DEFAULT_PORTS`, `CREDENTIAL_HEADERS` | `auth.py` |

**`params/`** — from `params.py`

| Module | Holds |
|---|---|
| `location.py` | `Location` |
| `base.py` | `Param` |
| `path.py`, `query.py`, `header.py`, `body.py` | `Path`, `Query`, `Header`, `Body` |

**`adapters/`** — from `adapters.py` and `structure.py`

| Module | Holds |
|---|---|
| `base.py` | `ResponseAdapter` |
| `converter.py` | `ModelConverter` |
| `dictionary.py` | `DictAdapter` |
| `stdlib.py` | `StdlibAdapter` |
| `pydantic.py` | `PydanticAdapter` |
| `msgspec.py` | `MsgspecAdapter` |
| `registry.py` | `AdapterRegistry` |
| `libraries.py` | `OWNING_ADAPTERS`, `MODEL_LIBRARIES`, `adapter_advice`, `model_libraries`, `value_libraries` |
| `parsing.py` | `parse_json` |
| `structure.py` | `SCALARS`, `PARSED`, `expect_mapping`, `build_value` and the other `build_*` functions |
| `fields.py` | `member_types`, `fill_type`, `wire_name` |
| `dumping.py` | `plain_value` |
| `mismatch.py` | `Mismatch` |

**`auth/`** — from `auth.py`

| Module | Holds |
|---|---|
| `base.py` | `Auth` |
| `none.py`, `bearer.py`, `api_key.py`, `basic.py` | `NoAuth`, `BearerAuth`, `ApiKeyAuth`, `BasicAuth` |

**`cache/`** — from `cache.py`

| Module | Holds |
|---|---|
| `cache.py` | `Cache`, `DEFAULT_TTL` |
| `async_cache.py` | `AsyncCache` |
| `memory.py` | `MemoryCache` |
| `sqlite.py` | `SQLiteCache` |
| `keys.py` | `request_key` |

**`codecs/`** — from `codecs.py`

| Module | Holds |
|---|---|
| `base.py` | `Codec` |
| `form_codec.py` | `FormCodec`, `FORM_MEDIA` |
| `csv_codec.py` | `CSVCodec` |
| `xml_codec.py` | `XMLCodec`, `local_name` |
| `xml_builder.py` | `StrictTreeBuilder` |
| `registry.py` | `DEFAULT_CODECS`, `find_codec` |
| `text.py` | `decode_text` |

**`transports/`** — from `transport.py`

| Module | Holds |
|---|---|
| `transport.py` | `SyncTransport` |
| `async_transport.py` | `AsyncTransport` |
| `httpx.py` | `HTTPXTransport` |
| `async_httpx.py` | `AsyncHTTPXTransport` |
| `httpx_messages.py` | `send_kwargs`, `complete_url`, `build_response`, `build_head`, `translate_errors` |
| `checks.py` | `require_sync`, `require_async`, `sends_coroutine` |

**`retry/`, `ratelimit/`, `pagination/`** — from the modules of the same name

| Module | Holds |
|---|---|
| `retry/policy.py` | `RetryPolicy`, `RETRY_STATUSES` |
| `retry/budget.py` | `RetryBudget` |
| `ratelimit/reading.py` | `RateLimit`, `integer_header` |
| `ratelimit/tracker.py` | `RateLimitTracker` |
| `pagination/guard.py` | `PageGuard`, `PAGE_CEILING` |
| `pagination/walk.py` | `paginate` |
| `pagination/async_walk.py` | `paginate_async` |

**`testing/`** — from `testing.py`

| Module | Holds |
|---|---|
| `recorded_call.py` | `RecordedCall` |
| `route.py` | `Route` |
| `router.py` | `MockRouter` |
| `transport.py` | `MockTransport` |
| `async_transport.py` | `AsyncMockTransport` |
| `manifest.py` | `from_manifest`, `media_type_of` |
| `chunks.py` | `chunk_body`, `CHUNK_SIZE` |

**`engine/`**

| Module | Holds | From |
|---|---|---|
| `runtime.py` | `Runtime` | `runtime.py` |
| `observers.py` | `RequestObserver`, `ResponseObserver` | `runtime.py` |
| `call.py` | `Call`, `strip_credentials`, `accepts_any_2xx` | `execution.py`, `pipeline.py` |
| `reply.py` | `Reply`, `head_of` | `execution.py` |
| `steps.py` | `Step`, `Steps` | `execution.py` |
| `requests.py` | `build_call`, `direct_call`, `follow_call` | `pipeline.py`, `runtime.py` |
| `bodies.py` | `encode_body`, `encode_part`, `to_builtins` | `pipeline.py` |
| `drivers.py` | `run_sync`, `run_async` | `execution.py` |
| `exchange.py` | `exchange`: one call, with revalidation | `execution.py` |
| `attempts.py` | `open_attempts`, `may_repeat` | `execution.py` |
| `hops.py` | `follow_hops`, `redirect_request`, `limit_timeout`, `REDIRECT_STATUSES` | `execution.py` |
| `entries.py` | `read_entry`, `write_entry` | `execution.py` |
| `responses.py` | `decode_result`, `decode_body`, `is_stream` | `pipeline.py` |
| `log.py` | `LOG` | `execution.py` |

**`clients/`** — from `client.py`

| Module | Holds |
|---|---|
| `base.py` | `BaseClient` |
| `client.py` | `Client` |
| `async_client.py` | `AsyncClient` |

**`binding/`** — from `binding.py`

| Module | Holds |
|---|---|
| `argument.py` | `ArgumentSpec` |
| `plan.py` | `BindingPlan` |
| `resolve.py` | `plan_binding`, `resolve_marker`, `annotated_marker`, `names_options`, `BOUND_PARAM_NAMES`, `BODY_PARAM_NAME` |
| `hints.py` | `type_hints`, `NamedAnnotation`, `MARKER_NAMES` |

**`components/`**

| Module | Holds | From |
|---|---|---|
| `declaration.py` | `Declaration` | `runtime.py` |
| `base.py` | `BaseComponent` | `runtime.py` |
| `component.py`, `async_component.py` | `SyncComponent`, `AsyncComponent` | `runtime.py` |
| `namespace.py`, `async_namespace.py` | `Namespace`, `AsyncNamespace` | `components.py` |
| `resource.py`, `async_resource.py` | `Resource`, `AsyncResource` | `components.py` |

**`mounts/`** — from `operations.py`

| Module | Holds |
|---|---|
| `mount.py` | `Mount` |
| `rules.py` | `check_mount` |
| `decorators.py` | `namespace`, `resource` |

**`operations/`**

| Module | Holds | From |
|---|---|---|
| `base.py` | `BaseOperation` | `operations.py` |
| `blocking.py` | `Operation` | `operations.py` |
| `awaited.py` | `AsyncOperation` | `operations.py` |
| `declarator.py` | `AsyncDeclarator` | `operations.py` |
| `decorators.py` | `operation`, `async_operation` | `operations.py` |
| `plan.py` | `RequestPlan` | `pipeline.py` |
| `arguments.py` | `plan_call`, `encode_argument` | `pipeline.py` |
| `results.py` | `process_response`, `check_media_type`, `UNLABELLED_MEDIA` | `pipeline.py` |

`twin.py` stays as it is. It is one job, and it is run by name.

### Changes beyond moving code

- `Runtime.plans` becomes `dict[Any, Any]`. The engine stores plans and never
  reads them, so naming `RequestPlan` there only recreated the loop.
  `plan_for` annotates what it takes out, so checking there is as strict.
- The two deferred client imports move to the top of their modules.

## Architectural responsibilities

A package imports only from packages in the layers above it in this table,
never from one in its own layer.

| Layer | Packages |
|---|---|
| 1 | `errors` |
| 2 | `messages` |
| 3 | `params`, `adapters`, `auth`, `cache`, `codecs`, `transports`, `retry`, `ratelimit`, `pagination`, `testing` |
| 4 | `engine`, `binding` |
| 5 | `clients`, `components` |
| 6 | `mounts`, `operations` |

There is one exception, in annotations only: `errors` names `Response`, because
an `HTTPStatusError` carries one.

### How this meets each goal

| Goal | Answer |
|---|---|
| End-user imports | Still one root, now with working types. Internal paths stay unsupported, as `docs/compatibility.md:11` says. |
| Finding code | The folder names the subject and the file names the class. |
| Local imports | A sibling is `from .base import BaseClient`. Another package is `from endpoint.messages import Request`. A long path therefore marks a boundary. |
| Utilities, classes, types | Each class has its own module. Helpers have modules named for their job (`segments`, `origins`, `bodies`), so there is no `utils`. |
| Room for features | A new implementation is a new file beside its siblings. |

### Where future work lands

| Work | Place |
|---|---|
| Another model library | A module in `adapters/`, plus entries in `registry.py` and `libraries.py` |
| Another HTTP library | A module per mode in `transports/` |
| Another codec, credential scheme or cache store | A module in that package |
| B-03 typed references | `clients/` |
| B-04 page types from an operation | A module in `operations/`, since `pagination/` may not import upward |
| B-05 marker defaults per operation | `binding/resolve.py` |
| B-06 model chosen by format | `operations/plan.py`, `operations/results.py` |
| B-07 error bodies through codecs | `errors/status.py`, `engine/responses.py` |
| B-08 date-form `Retry-After` | `messages/response.py` |

## Public interface changes

None to `endpoint` or `endpoint.testing`. `python -m endpoint.twin` is
unchanged.

Unsupported paths that disappear: `endpoint.client`, `.transport`, `.paths`,
`.request`, `.response`, `.streaming`, `.structure`, `.runtime`, `.pipeline`
and `.execution`. The other names survive as packages, but some of their
contents move: `same_origin` leaves `endpoint.auth`, and `encode_query` leaves
`endpoint.params`. Nothing in `scrydex/` or `integrity/` imports Endpoint.

## Implementation options

1. **Leave it flat and fix findings 1, 7 and 8.** Cheapest, but the mixed
   modules and the loop remain.
2. **Four packages, one per layer, with related classes sharing a module.**
   About 34 modules. It fixes the loop and imports faster, but many modules
   still hold several classes.
3. **One class or one job per module, in packages by subject.**
4. **Option 3 inside a `declaration/` folder** for `params`, `binding`,
   `components`, `mounts` and `operations`. The import standard allows one
   level of package, so these could not import each other directly.
5. **Folders by kind: `utils/`, `types/`, `protocols/`.** One change to
   adapters would touch three folders, and the coding standard requires names
   by domain.

## Recommended implementation

Option 3. It follows the owner's rule, and each file can be read, tested and
replaced alone.

Two placements are easy to get wrong:

- **`PathTemplate` belongs in `messages/`.** Clients use it and mounts use
  clients. In a package shared with mounts, it causes an import failure.
- **`check_fixed` belongs in `messages/segments.py`.** Components and
  operations both use it, and operations import components.

### Costs

- **Importing takes about 145 ms longer**, roughly 40% more, because Python
  opens 137 files instead of 25. It is paid once per process, so it matters
  most to command-line tools and serverless functions.
- **Following one call opens more files.** `run_sync` to `follow_hops` is one
  file today and four afterwards.
- **18 more `__init__.py` files** list what other packages use and must be kept
  current.
- **Many tabs share a name.** Eight packages have a `base.py`.
- **`git blame` needs `-C`** to follow code into the split files.
- **`pydantic.py`, `msgspec.py` and `httpx.py` share names with the libraries
  they wrap.** Imports resolve correctly, but running one directly as a script
  would not.
- **Learnings in `.trail/learnings/` cite old paths.** They are never edited,
  so those references go stale.

### Deliberately left out

| Not proposed | Why |
|---|---|
| Moving or splitting tests | Unchanged tests are the proof that the move is safe. `test_core.py` covers many modules and should be split afterwards. |
| `tests/unit`, `contract`, `integration` | The roadmap says to create them when needed. There are 14 test files. |
| Applying the rule to `examples/` | They show how small an SDK can be. |
| Loading packages lazily to win back import time | It hides names from type checkers unless each is declared twice. Worth revisiting if someone reports the cost. |
| Trimming the 88 names | The examples use 42, but removing names is an API decision, not a layout one. |

## Roadmap

**Before Phase 2, commit the current work.** Eight framework modules are
untracked and 15 more files in `src/endpoint/` have uncommitted edits. Moving
them now would lose history and collide with whoever is editing. No other work
should touch `src/endpoint/` while a phase is in progress.

Run the phases in order, with one commit per package. Each phase leaves the
framework working.

| Phase | Change | Dissolves | Gate |
|---|---|---|---|
| 1 | Add `py.typed`. Make `tests/test_docs.py:36` reject documented imports from any submodule but `testing`, and fix the one at `examples/congress/reference.md:161`. | nothing | CI runs `mypy` on a small file against the installed wheel, with no `import-untyped` |
| 2 | `errors/`, `messages/`, `params/` | `errors`, `params`, `paths`, `request`, `response`, `streaming` | Standard gate |
| 3 | `adapters/`, `auth/`, `cache/`, `codecs/`, `transports/`, `retry/`, `ratelimit/`, `pagination/`, `testing/` | the modules they come from | Standard gate |
| 4 | `clients/`, `binding/`, `mounts/`, `operations/` | `client`, `binding`, `operations` | Standard gate |
| 5 | `engine/`, `components/`, and the plan modules in `operations/` | `runtime`, `pipeline`, `execution`, `components` | Standard gate, and the three-way loop is gone |
| 6 | Correct `docs/architecture.md` and `docs/execution.md`. Add `tests/test_layers.py`. | nothing | The test fails when an import breaks the layer table, or when a module outside `errors/` gains a second class |

**Standard gate:** `pytest`, `mypy`, `pyright` and `ruff` pass, and
`check_imports.py src --root endpoint` reports 0 violations.

Phases 2 to 5 move code without rewriting it. A bug found on the way is logged
in `development/issues.md`, not fixed in the same commit.

## Compatibility

Code importing from `endpoint` or `endpoint.testing` is unaffected. No aliases
are left at the old paths: nothing is published, and the policy never supported
them. The logger name `endpoint` and stored cache entries do not change.

## Testing strategy

Run on 2026-12-21 on Windows, Python 3.14.7, in scratch copies:

| Check | Today | After phase 2, 3, 4 | After phase 5 |
|---|---|---|---|
| `pytest` | 539 passed | 539 passed each | 539 passed |
| `mypy` strict | clean | clean each | clean |
| `pyright` | 0 errors | not run | 0 errors |
| `check_imports.py` | 0 violations | 0 violations each | 0 violations |
| Loops between units, annotations included | 2 | 2 each | 1, the `errors` exception |
| Types seen by a user of the wheel | `Any` | not run | correct |
| `import endpoint`, median of 10 runs | 336 and 338 ms | not run | 488 and 485 ms |

Four test files need edits: seven import lines, and the clock fixture in
`test_execution.py:180`. That fixture replaces `time` in `execution`, and must
now replace it in `attempts`, `drivers` and `hops`. No assertion changed.

Not tested: Python 3.12, the oldest supported dependencies, Linux, `ruff`, and
the new tests in phases 1 and 6. The copy was made by a script that dropped
module docstrings and section banners, so the real move must carry those over.
Line counts will rise slightly when it does.

## Acceptance criteria

- `endpoint.__all__` holds the same 88 names.
- A user's type checker reads Endpoint's types from the installed wheel.
- No module outside `errors/` holds more than one class.
- No import breaks the layer table.
- A test enforces both of those rules.
- Every existing assertion passes unchanged.
- `docs/architecture.md` describes the order the code follows.

## Owner decision

| # | Question | Default |
|---|---|---|
| 1 | Do phases 2 to 6 land before `0.1.0` is published? Internal paths are unsupported either way, but people import them regardless, and moving is free until then. | Yes. Phase 1 lands first whatever the answer. |
| 2 | Should `errors/` also hold one class per module? That gives 23 modules, most of them a docstring. | No. Keep them grouped by what failed. |
| 3 | Is about 145 ms of extra import time acceptable? | Yes. It is paid once, and Endpoint is mostly used in long-running programs. |

## Remarks

`AGENTS.md:43` says development notes live in `local/<package>/`, while
`development/roadmap.md` §5 puts them here in `development/`. This proposal
follows the roadmap. One of the two should be corrected.

## Result

Implemented in one commit per package. Each was tested before the next.

| Check | Result |
|---|---|
| `pytest`, Python 3.14 and 3.12 | 675 passed: the original 539 and 136 layer tests |
| `pytest`, Python 3.12 with the oldest dependencies | 613 passed; Congress and one Stripe test left out, as in CI |
| `mypy`, `pyright`, `ruff`, `check_imports.py` | clean |
| Definitions compared before and after | 210 of 210 present; 4 differ, all named under "Changes beyond moving code" |
| Types seen by a user of the wheel | correct |
| `import endpoint`, median of 10 runs, measured twice | 333 and 315 ms before, 343 and 341 ms after |

The import cost was about 10 to 25 ms, not the 145 ms estimated above.

Not tested: Linux, and the changed CI workflow.
