# Endpoint - Refactoring Review

A review of every module in `endpoint/src/endpoint` for refactors that make
the code clearly simpler, safer or easier to extend. Written 2026-12-25
against `main` at `29f9be5`. The prompt is
`local/endpoint/prompts/endpoint-refactoring.md`.

Every refactor below was applied to a throwaway copy of `29f9be5`, checked
with the project's tests, linter and type checkers, compared with the
baseline, and thrown away. The document describes the changes; it holds no
refactored code.

## Contents

1. [Summary](#summary)
2. [Overview](#overview)
3. [Rating key](#rating-key)
4. [How each refactor was tested](#how-each-refactor-was-tested)
5. [Refactors by module](#refactors-by-module)
6. [Modules that need no changes](#modules-that-need-no-changes)
7. [Candidates tried and rejected](#candidates-tried-and-rejected)
8. [Suggested order](#suggested-order)
9. [Bugs and missing features](#bugs-and-missing-features)

## Summary

**Reviewed commit:** `29f9be5` (`main`, "Create endpoint-refactoring.md").

**Baseline** (Python 3.13.18, httpx2 2.13.1, Pydantic 2.13.5, pytest 9.1.1,
ruff 0.16.9, mypy 2.3.1, pyright 1.1.414; run from `endpoint/`):

| Check | Result |
|---|---|
| `pytest -q --continue-on-collection-errors` | 3411 passed, 16 skipped, 1 failed, 8 files not collected |
| `ruff check src tests examples scripts` | clean |
| `mypy` (project config, strict) | 12 errors, all in `examples/stripe` and `examples/fred` models |
| `mypy src/endpoint` | clean, 160 files |
| `pyright` and `pyright --pythonversion 3.14` | 14 errors each, all in `adapters/msgspec.py` and `examples/stripe` |

msgspec and Hypothesis are not installed in the review environment, and
installing them needed the owner's approval, so they were left out. Every
failure and error above comes from that:

- Not collected (msgspec): `tests/test_adapters.py`, `tests/test_formats.py`,
  `tests/test_generics.py`, `tests/test_references.py`,
  `examples/fred/tests/test_fred.py`,
  `examples/pokemon/tests/test_model_libraries.py`,
  `examples/stripe/tests/test_stripe.py`.
- Not collected (Hypothesis): `tests/test_properties.py`.
- Failed (msgspec):
  `tests/test_failures.py::test_a_body_nested_too_deeply_is_a_decoding_error[msgspec]`.
- So `adapters/msgspec.py` was reviewed by reading only. For the adapter
  refactors, a stand-in `msgspec` module let the three adapter test files
  import; their tests that need real msgspec still failed, the same way
  before and after each change.

**Overall health: good.** 130 of 160 modules need nothing. The
one-job-per-module layout holds, the engine really is written once for both
modes (only `engine/drivers.py` comes in a pair), and the per-mode pairs
outside it differ only where the mode does. Most findings are the same
small rule written in two to five places, and a few loose types. One
refactor also closes a resource leak.

**Top three:**

1. [Refuse awaited settings before the transport is made](#1-refuse-awaited-settings-before-the-transport-is-made)
   (high, medium): today a blocking client with an awaited `refresh` leaves
   an `httpx2.Client` open.
2. [One home for the HTTPX transports' constructor rules](#4-one-home-for-the-httpx-transports-constructor-rules)
   (medium, medium): every constructor fix lands twice, and the open
   CONTRACT-0082 needs it again.
3. [One `headers_without` for every header filter](#7-one-headers_without-for-every-header-filter)
   (medium, large): the credential, redirect and cache-key rules each
   re-spell the same case-insensitive filter.

## Overview

| # | Module | Lines | Short title | Priority | Effort |
|---:|---|---|---|---|---|
| 1 | `clients/base.py` | 169, 206-223 | Refuse awaited settings before the transport is made | high | medium |
| 2 | `clients/client.py`, `clients/async_client.py` | 49-55, 44-50 | Type each client's transport by its mode | low | medium |
| 3 | `clients/checks.py`, `components/base.py` | 25-47, 95-104 | One host check for clients and components | medium | large |
| 4 | `transports/httpx.py`, `transports/async_httpx.py` | 69-102, 68-104 | One home for the HTTPX transports' constructor rules | medium | medium |
| 5 | `transports/httpx_messages.py`, `testing/router.py` | 59, 110, 179 | Stop lowercasing headers that `Response` lowercases | low | medium |
| 6 | `testing/sendable.py` | 1-125 | Move `check_sendable` into `transports` | low | medium |
| 7 | `engine/call.py`, `engine/hops.py`, `engine/exchange.py` | 79-82, 161-164, 212-215, 127-130 | One `headers_without` for every header filter | medium | large |
| 8 | `engine/responses.py` | 82-102 | `decode_result` reads the error map from the call | medium | large |
| 9 | `engine/exchange.py` | 34-39 | Rename the second `BODY_HEADERS` | low | small |
| 10 | `engine/requests.py` | 57 | Type `build_call(accepts=)` | low | small |
| 11 | `messages/query.py`, `messages/request.py` | 87-104, 74 | Say that query values may be bytes | medium | medium |
| 12 | `ratelimit/reading.py` | 64-66 | Use the header constants as `RateLimit.read` defaults | low | small |
| 13 | `binding/hints.py`, `adapters/generics.py` | 41-42, 37-38 | Define `UNRESOLVED` once | low | medium |
| 14 | `binding/generics.py` | 104-114 | Resolve a text type argument with `written_arguments` | low | medium |
| 15 | `testing/manifest.py` | 19-24 | Type `from_manifest` by mode | medium | medium |
| 16 | `testing/router.py` | 66, 156 | Type the mock's script queue | low | small |
| 17 | `operations/base.py` | 348-452 | Move the page walk into `operations/pages.py` | low | large |

One high, six medium and ten low.

## Rating key

**Priority** is the cost of leaving the code as it is.

- **High:** likely to cause bugs, blocks or complicates planned work, or
  makes developers building on Endpoint work around it.
- **Medium:** slows regular changes, such as the same edit in several
  places, but the code works and extends safely.
- **Low:** a real gain in clarity or consistency; leaving it does little
  harm.

**Effort** is the work to finish it properly, tests and docs included.

- **Small:** one module, no public API change, few or no test changes.
- **Medium:** two to four modules, or new or noticeably changed tests. The
  public API stays compatible.
- **Large:** five or more modules, a breaking public API change, or work in
  stages.

Where an item meets two levels, it takes the higher.

## How each refactor was tested

Each refactor was applied to a full copy of `endpoint/` made from
`29f9be5`. pytest ran inside the copy, so its own `pythonpath` setting
loaded the copy's `src` (the trap recorded in learning `l-7c5efcfa`). One
copy was broken on purpose first, and its tests failed, which shows the
copy was the code under test.

Each copy then ran the five baseline checks. "Same as baseline" below means
all five matched exactly. A copy that changed a recorded signature also
fails `tests/test_public_interface.py::test_the_public_interface_is_the_recorded_one`
until `tests/public_interface.txt` is regenerated; that is noted where it
happens and is part of the effort. Line counts are the source lines the
trial removed and added.

## Refactors by module

### clients

### 1. Refuse awaited settings before the transport is made

- **Location:** `endpoint/src/endpoint/clients/base.py`, line 149 (the
  comment), 169 (`self.check_cache(cache)`), 206-208 (default transport),
  215 (`check_transport`), 218-223 (inline `refresh` check) and 308-313
  (`BaseClient.check_cache`), all in `BaseClient`;
  `endpoint/src/endpoint/clients/client.py`, lines 57-73
  (`Client.check_cache`).
- **Problem:** "can this mode use this setting" is answered three ways: a
  hook for the transport, a hook only `Client` overrides for the cache, and
  an inline check for `auth.refresh` that reads the transport. Because the
  last one needs the transport, it runs after `default_transport()` has
  built an `HTTPXTransport`, so a blocking client given an awaited
  `refresh` raises and leaves that `httpx2.Client` open. The comment at
  line 149 says the opposite.
- **Refactor:** Widen `Client.check_cache` into one hook that refuses both
  an awaited cache `get` and an awaited `refresh`, called where
  `check_cache` is called today, before any transport exists. The base
  keeps only the `asyncio.Lock()` choice. The new hook name joins
  `CLIENT_NAMES`; avoid `check_mode`, which `Mount` already uses.
- **Tested:** Same as baseline except the public-interface record (the
  hook's name and signature change). A temporary script that counts
  `HTTPXTransport`s built for `Client(auth=<awaited refresh>)` found 1
  left open before and 0 made after. ruff flagged one docstring line over
  79 columns. Covered by
  `tests/test_renewal.py::test_an_awaited_refresh_is_refused_when_a_blocking_client_is_made`
  and `tests/test_client.py::test_a_blocking_client_refuses_an_awaited_cache`;
  none of them checks the transport is closed, because they pass mock
  transports. -20/+13 lines.
- **Risk:** The refusal messages stay the same. `Client.check_cache` and
  `AsyncClient.check_cache` are in the recorded public interface but not in
  the docs; keeping the name `check_cache` avoids the record change at the
  cost of a misleading name.
- **Priority:** high, because the current placement already causes a leak
  in real use, where no mock transport is passed.
- **Effort:** medium, because it touches two modules plus the
  public-interface record, and needs a test that checks no transport is
  left open.

### 2. Type each client's transport by its mode

- **Location:** `endpoint/src/endpoint/clients/client.py`, lines 49-55
  (`default_transport`, `check_transport`) and 83 (`self.transport.close()`);
  `endpoint/src/endpoint/clients/async_client.py`, lines 44-50 and 60;
  `endpoint/src/endpoint/clients/base.py`, lines 215 and 294-306.
- **Problem:** `require_sync` and `require_async` return `SyncTransport`
  and `AsyncTransport`, but the clients type the result `Any`, so a missing
  `await` on `self.transport.close()` passes the type checkers.
  `Runtime.transport` stays `Any` on purpose; this is only the two client
  classes.
- **Refactor:** Annotate `transport` on `Client` and `AsyncClient` with
  their mode's protocol, and have `default_transport` and
  `check_transport` return it.
- **Tested:** Same as baseline except the public-interface record. With
  the `await` removed from `async_client.py:60`, mypy said nothing before
  and reported it after (pyright said nothing either way). -4/+8 lines.
- **Risk:** Annotations only. An SDK that overrides `default_transport` and
  returns something else now gets a type error, which is the point.
- **Priority:** low, because the one place it guards is covered by tests.
- **Effort:** medium, because it touches two modules plus the
  public-interface record.

### 3. One host check for clients and components

- **Location:** `endpoint/src/endpoint/clients/checks.py`, lines 25-47
  (`check_host`); `endpoint/src/endpoint/clients/base.py`, line 150 (its
  caller); `endpoint/src/endpoint/components/base.py`, lines 76-79 (the
  docstring listing the rules) and 95-104 (`BaseComponent.__init_subclass__`);
  `endpoint/src/endpoint/messages/addresses.py` (`is_sendable`, the new
  home).
- **Problem:** Both run `check_late_password`, then `is_sendable`, then the
  `?`/`#` test, each with its own message, and both docstrings restate the
  rule list. Clients and components share a layer, so `tests/test_layers.py`
  stops one from importing the other, and a new host rule has to be added,
  and documented, twice.
- **Refactor:** Move one `check_host(setting, host)` into
  `messages/addresses.py` beside `is_sendable`, taking the setting's name
  as `check_late_password` already does. Call it from the client and the
  component hook, and delete the copy in `clients/checks.py` and the inline
  block.
- **Tested:** Same as baseline in two independent trials. The tests match
  only "not a URL" and "HOST", so a merged message passes; keep the
  client's hint "set QUERY_PARAMS or params=" for clients only, since
  components have no `QUERY_PARAMS`. Covered by
  `tests/test_binding.py::test_a_components_host_is_checked` and
  `tests/test_client.py::test_a_host_that_cannot_be_reached_is_refused`,
  among five tests. -41/+24 lines.
- **Risk:** Error wording only. `check_host` is not in `endpoint.__all__`.
- **Priority:** medium, because every host rule has to be written in two
  places.
- **Effort:** large, because it touches five modules
  (`messages/addresses.py`, `messages/__init__.py`, `clients/checks.py`,
  `clients/base.py`, `components/base.py`), though each edit is small.

### transports

### 4. One home for the HTTPX transports' constructor rules

- **Location:** `endpoint/src/endpoint/transports/httpx.py`, lines 69-102
  (`HTTPXTransport.__init__`); `endpoint/src/endpoint/transports/async_httpx.py`,
  lines 68-104 (`AsyncHTTPXTransport.__init__`).
- **Problem:** The two bodies match line for line (the lent-client kind
  check, the refusal of options beside a lent client, the cookie jar,
  `watch_log()`, the `Fraction`/`Decimal` conversion, the 30 s default) and
  differ only in the client class. Fixes already landed twice
  (CONTRACT-0079, SECURITY-0006), and the open CONTRACT-0082 names both
  methods.
- **Refactor:** Move the checks and option preparation into one function
  in a new module, `transports/client_options.py`, that raises the same
  errors and returns the new client's keyword arguments. Each `__init__`
  then keeps only `owns_client` and the client it builds; sending and
  streaming stay per mode.
- **Tested:** Same as baseline, plus one test more, because
  `tests/test_layers.py` checks the new module. 18 temporary tests pinned
  today's behaviour first (exact messages for a lent client given options,
  the wrong-client message for both kinds, `Fraction`/`Decimal`/`None`/`int`
  timeouts, the cookie jar and log filter, a lent client left open) and
  passed before and after. No existing test covers the lent client given
  options. -75/+10 lines plus a 56-line module.
- **Risk:** Constructor behaviour is pinned by the temporary tests; keep
  them. No public signature changes.
- **Priority:** medium, because every constructor rule is edited twice and
  one open contract already needs the next edit.
- **Effort:** medium, because it touches three modules and needs the
  characterisation tests kept.

### 5. Stop lowercasing headers that `Response` lowercases

- **Location:** `endpoint/src/endpoint/transports/httpx_messages.py`, line
  59 (`build_response`) and 110 (`build_head`);
  `endpoint/src/endpoint/testing/router.py`, line 179 (`MockRouter.resolve`).
- **Problem:** All three build `{k.lower(): v ...}` before constructing a
  `Response`, whose `__post_init__` (`messages/response.py:96-97`) wraps
  the mapping in `Headers`, which lowercases it again
  (`messages/headers.py:23-24`). The copies are dead work and suggest that
  `Response` needs lowercased input.
- **Refactor:** Pass `raw.headers` and `route.headers` straight to
  `Response`.
- **Tested:** Same as baseline. Covered by
  `tests/test_transports.py::test_the_head_of_a_stream_has_the_headers_that_came`
  and `tests/test_testing.py::test_the_mock_records_and_matches_as_documented`.
  -3/+3 lines.
- **Risk:** None seen; `Headers` is the one place that defines the casing.
- **Priority:** low, because it costs a little time and some clarity, no
  correctness.
- **Effort:** medium, because it touches two modules, though trivially.

### 6. Move `check_sendable` into `transports`

- **Location:** `endpoint/src/endpoint/testing/sendable.py`, lines 1-125
  (`check_sendable`, `length_fits`, `multipart_length`);
  `endpoint/src/endpoint/testing/router.py`, lines 15 and 121 (its only
  caller); `endpoint/src/endpoint/transports/__init__.py`.
- **Problem:** `docs/architecture.md` says `httpx2` is imported only inside
  a transport. `testing/sendable.py` is the one module outside `transports/`
  that imports it (lines 38 and 116), and it mirrors refusals that
  `transports/httpx_messages.py` words the same way. On the next transport
  library change this file is the one easy to miss, and
  `tests/test_layers.py` does not catch it.
- **Refactor:** Move the module unchanged to `transports/sendable.py`,
  export `check_sendable` from `transports`, and import it from there in
  the router, which layer 7 may do. A layer test that only `transports/`
  imports `httpx2` would then hold.
- **Tested:** Same as baseline. Afterwards `httpx2` appears only under
  `transports/`. Covered by the mock-refusal tests in
  `tests/test_testing.py`. -1/+3 lines, plus the moved file.
- **Risk:** `endpoint.transports.__all__` gains one name;
  `endpoint.__all__` and `endpoint.testing.__all__` do not change.
- **Priority:** low, because it works today and only the stated layering
  rule is broken.
- **Effort:** medium, because it touches three modules.

### engine

### 7. One `headers_without` for every header filter

- **Location:** `endpoint/src/endpoint/engine/call.py`, lines 79-82
  (`strip_credentials`); `endpoint/src/endpoint/engine/hops.py`, lines
  161-164 (`follow_hops`, the `Host` drop) and 212-215
  (`redirect_request`); `endpoint/src/endpoint/engine/exchange.py`, lines
  127-130 (`answers_key`); `endpoint/src/endpoint/operations/pages.py`,
  lines 29 and 203-209 (`headers_without`, callers at 78, 100 and 224);
  `endpoint/src/endpoint/messages/request.py` (the new home).
- **Problem:** The engine spells out the same case-insensitive comprehension
  four times, while `operations/pages.py` already has it as a named helper
  that the engine's layer cannot import. These are the credential,
  redirect and cache-key rules, where one missed `.lower()` would send a
  credential on or break a key.
- **Refactor:** Move `headers_without` unchanged into
  `messages/request.py` and export it from `endpoint.messages`. Replace the
  four comprehensions with calls, and have `pages.py` import it instead of
  defining it.
- **Tested:** Same as baseline. Breaking the moved helper failed 100 tests,
  among them
  `tests/test_execution.py::test_a_redirect_off_the_origin_drops_every_credential`,
  `::test_a_303_drops_what_describes_the_body_it_drops` and
  `::test_a_stored_body_is_used_only_after_a_304`, so it is well covered.
  -28/+23 lines.
- **Risk:** `endpoint.messages.__all__` gains a name; nothing public
  changes.
- **Priority:** medium, because a change to how headers are matched has to
  be made in five places, three of them about credentials.
- **Effort:** large, because it touches six modules, each by a line or two.

### 8. `decode_result` reads the error map from the call

- **Location:** `endpoint/src/endpoint/engine/responses.py`, lines 82-102
  (`decode_result`, parameter `errors`); `endpoint/src/endpoint/components/base.py`,
  lines 263-285 (`BaseComponent._direct_call`, the 3-tuple);
  `endpoint/src/endpoint/components/component.py` and
  `async_component.py`, lines 90-95; `endpoint/src/endpoint/clients/client.py`,
  lines 156 and 188; `endpoint/src/endpoint/clients/async_client.py`, lines
  133 and 165.
- **Problem:** Every caller passes the same error map twice: once to build
  the `Call`, whose `errors` the retry policy classifies by
  (`engine/attempts.py:94-98`), and again to `decode_result` to raise.
  Learning `l-a07d795d` records that classifying for retry and for raising
  by separate paths lets an error be raised as one kind and retried as
  another; two arguments that must always match are that risk. Components
  return a 3-tuple only to carry the copy.
- **Refactor:** Have `decode_result` take the `Call` and raise with
  `call.errors`. `BaseComponent._direct_call` then returns `(runtime, call)`
  as the client's already does, and the six call sites pass the call.
- **Tested:** Same as baseline. Replacing `call.errors` with `{}` failed
  `tests/test_client.py::test_an_undeclared_call_reads_the_clients_error_map`
  and `tests/test_declarations.py::test_a_followed_url_uses_the_client_error_map`,
  among others. -17/+15 lines.
- **Risk:** `decode_result` and `_direct_call` are internal; no public
  change.
- **Priority:** medium, because the two maps agree today, but every new
  undeclared-call path has to keep them in step by hand.
- **Effort:** large, because it touches six modules.

### 9. Rename the second `BODY_HEADERS`

- **Location:** `endpoint/src/endpoint/engine/exchange.py`, lines 29
  (`__all__`), 34-39 (definition), 53 (docstring) and 103 (use);
  `endpoint/src/endpoint/engine/hops.py`, lines 39 and 49-64 (the other
  one).
- **Problem:** Two sibling modules export one name for two different sets:
  three headers a 304 does not replace, and thirteen dropped when a 303
  becomes a GET. An import from the wrong module silently changes the 304
  merge or the 303 rewrite. Nothing outside each module imports either.
- **Refactor:** Rename the one in `exchange.py` after its job, such as
  `STORED_BODY_HEADERS`, and rewrap the docstring line it lengthens.
- **Tested:** Same as baseline except one new ruff E501 on that docstring
  line, which the rewrap removes. Covered by
  `tests/test_execution.py::test_a_304s_headers_replace_the_stored_ones`.
  -4/+4 lines.
- **Risk:** None; `engine.__all__` is internal.
- **Priority:** low, because only a wrong future import would hurt.
- **Effort:** small, because it is one module.

### 10. Type `build_call(accepts=)`

- **Location:** `endpoint/src/endpoint/engine/requests.py`, line 57
  (`build_call`), and its `TYPE_CHECKING` imports at 35.
- **Problem:** `accepts` is always a status predicate, and `Call.accepts`
  is typed `Callable[[int], bool]` (`engine/call.py:54`), but the builder
  takes `Any`, so a wrong value is caught only when a call runs.
- **Refactor:** Annotate it `Callable[[int], bool]`.
- **Tested:** Same as baseline. -2/+2 lines.
- **Risk:** None; `build_call` is internal.
- **Priority:** low, because every current caller is right.
- **Effort:** small, because it is one module.

### messages

### 11. Say that query values may be bytes

- **Location:** `endpoint/src/endpoint/messages/query.py`, lines 87-104
  (`encode_params`, its `Any` local at 98 and the `Any` import at 12);
  `endpoint/src/endpoint/messages/request.py`, lines 38 and 74
  (`Request.params`) and 119 (`with_params`);
  `endpoint/src/endpoint/engine/runtime.py`, lines 63 and 120
  (`Runtime.query_params`); `endpoint/src/endpoint/testing/recorded_call.py`,
  lines 22, 31 and 38-43 (`RecordedCall.query`, `query_map`).
- **Problem:** `encode_params` keeps bytes on purpose (its docstring says
  so), but returns `list[tuple[str, str]]`, and an `Any`-typed local hides
  the mismatch. Bytes from `QUERY_PARAMS` or `RequestOptions.params` reach
  `Request.params` and `RecordedCall.query` typed as text. One reader that
  trusted the type already fails (bug B1 below), and SDK authors writing a
  transport, cache or test assertion get the same false promise.
- **Refactor:** Widen the four annotations to `str | bytes` and drop the
  `Any` local. The type checkers then show every reader that must handle
  bytes. Refusing or decoding bytes instead would be a behaviour change and
  the owner's decision.
- **Tested:** Same as baseline except the public-interface record (the
  `Request` signature). A temporary test pinned today's bytes behaviour
  and passed before and after. -12/+13 lines.
- **Risk:** Runtime unchanged. The types of `endpoint.Request.params` and
  `endpoint.testing.RecordedCall.query` widen, so code that treats a value
  as text now fails type checking, which is correct.
- **Priority:** medium, because the false type has already hidden one
  crash.
- **Effort:** medium, because it touches four modules plus the record.

### ratelimit

### 12. Use the header constants as `RateLimit.read` defaults

- **Location:** `endpoint/src/endpoint/ratelimit/reading.py`, lines 64-66
  (`RateLimit.read`); the constants are at 15-22.
- **Problem:** `RateLimitTracker` and `RateLimitReset` take their defaults
  from `LIMIT_HEADER`, `REMAINING_HEADER` and `RESET_HEADER`; `RateLimit.read`
  spells out the same strings, so a default changes in two places.
- **Refactor:** Use the three constants as its defaults.
- **Tested:** Same as baseline. Covered by
  `tests/test_ratelimit.py::test_a_known_reading_answers_for_itself`.
  -3/+3 lines.
- **Risk:** None; the values are the same.
- **Priority:** low, because the strings agree today.
- **Effort:** small, because it is one module.

### binding and adapters

### 13. Define `UNRESOLVED` once

- **Location:** `endpoint/src/endpoint/binding/hints.py`, lines 41-42 (and
  `__all__` at 36); `endpoint/src/endpoint/adapters/generics.py`, lines
  37-38; `endpoint/src/endpoint/adapters/__init__.py`.
- **Problem:** Both are `(NameError, TypeError, AttributeError,
  SyntaxError)` with the same docstring, and together they define "an
  annotation that cannot be resolved" for the whole package: binding uses
  one for operations and mounts, adapters the other for model fields. If
  one gains an exception and the other does not, an unresolvable
  annotation becomes a `DefinitionError` on one side and a raw error on
  the other.
- **Refactor:** Export the adapters copy from `endpoint.adapters` and have
  `binding/hints.py` import it (layer 4 may import from layer 3). Binding
  keeps re-exporting it, so its importers do not change.
- **Tested:** Same as baseline in two independent trials, and the same
  adapter-test results under the stand-in `msgspec`. Covered by
  `tests/test_binding.py::test_an_annotation_that_cannot_be_resolved_is_refused`.
  -2/+4 lines.
- **Risk:** None; no public name changes.
- **Priority:** low, because the two copies agree today.
- **Effort:** medium, because it touches three modules.

### 14. Resolve a text type argument with `written_arguments`

- **Location:** `endpoint/src/endpoint/binding/generics.py`, lines 104-114
  (`type_argument`) and the imports only that block uses (10, 20, 31-34);
  `endpoint/src/endpoint/adapters/generics.py`, lines 187-204
  (`written_arguments`).
- **Problem:** `type_argument` resolves a quoted argument such as
  `Page["Card"]` with its own copy of what `written_arguments` already does
  for the same kind of value, with the same error message. The copy drops
  `include_extras`, uses `sys.modules[...]` where the other uses `.get`,
  and names the class by `__name__` where the other uses `__qualname__`.
- **Refactor:** Replace the block with a call to `written_arguments` and
  export it from `endpoint.adapters`. That removes four imports, and
  `binding/generics.py` stops depending on `binding/hints.py`.
- **Tested:** Same as baseline in two independent trials. A temporary test
  compared both versions on dataclass and `Generic` forms, text and
  non-text arguments, a Pydantic generic and four unresolvable names, and
  matched except in two edge cases: a quoted `"Annotated[Card, 'x']"` now
  keeps its metadata, as the unquoted form already does (bug B7), and a
  local class's message names its qualified name. Its main tests are in
  `tests/test_references.py`, which needs msgspec and did not run here.
  -15/+5 lines.
- **Risk:** The two edge cases above change; the first is a fix. Run
  `tests/test_references.py` with msgspec before merging.
- **Priority:** low, because only a quoted, annotated argument behaves
  differently today.
- **Effort:** medium, because it touches three modules and should get a
  test for the quoted `Annotated` case. Do it with item 13; both edit the
  same export lines.

### testing

### 15. Type `from_manifest` by mode

- **Location:** `endpoint/src/endpoint/testing/manifest.py`, lines 19-24
  (`from_manifest`, `-> MockRouter`) and the import at 11.
- **Problem:** It returns `MockTransport` or `AsyncMockTransport` but is
  typed `MockRouter`, which has no `send`, `stream` or `close`. mypy
  rejects `from_manifest(path).send(...)`, the use in
  `tests/test_testing.py:252`; passing it to a client works only because
  the client's transport parameter is `Any`. SDK authors calling it
  directly in their tests have to cast.
- **Refactor:** Add two overloads keyed on `is_async: Literal[False]` and
  `Literal[True]`, with a `bool` fallback returning the union.
- **Tested:** Same as baseline except the public-interface record line for
  `from_manifest`. A scratch file calling `.send()` type-checks after the
  change. -3/+24 lines.
- **Risk:** The return type narrows, which is compatible.
- **Priority:** medium, because developers using it directly have to work
  around the type.
- **Effort:** medium, because it changes a documented signature and the
  record.

### 16. Type the mock's script queue

- **Location:** `endpoint/src/endpoint/testing/router.py`, lines 66
  (`self.queues`), 156 (`route: Any`) and the `Any` import at 20.
- **Problem:** The queue only ever holds `Route | Exception` (see `script`,
  74-99), but is typed `Any`, which switches off checking in `resolve`.
- **Refactor:** Type it `list[Route | Exception]` and let `route` infer.
- **Tested:** Same as baseline. Covered by
  `tests/test_testing.py::test_a_scripted_answer_comes_before_a_hosts_plain_route`.
  -3/+2 lines.
- **Risk:** None; `queues` is not in the public record.
- **Priority:** low, because the code is right today.
- **Effort:** small, because it is one module.

### operations

### 17. Move the page walk into `operations/pages.py`

- **Location:** `endpoint/src/endpoint/operations/base.py`, lines 348-422
  (`BaseOperation.page_calls`), 424-452 (`read_next`) and the imports only
  they use (3, 6-7, 12, 44, 48-56); `endpoint/src/endpoint/operations/pages.py`,
  lines 26-37 (`__all__`); `endpoint/src/endpoint/operations/blocking.py`
  and `awaited.py`, line 80.
- **Problem:** `BaseOperation` turns a declaration into calls, and also
  walks pages. The walk's seven helpers live in `pages.py`, exported only
  for these two methods, so a paging change touches both modules. The
  owner's one-job-per-module rule points the other way.
- **Refactor:** Move both methods into `pages.py` as functions that take
  the operation, typed under `TYPE_CHECKING`, and call them from the two
  callers. The helpers leave `__all__`. `base.py` falls from 501 to about
  380 lines.
- **Tested:** Same as baseline except the public-interface record and one
  unused import ruff flagged. Covered by `tests/test_pages.py` (28 tests),
  `tests/test_page_identity.py` and `tests/test_items.py`. -121/+119 lines.
- **Risk:** `Operation.page_calls` and `Operation.read_next` leave the
  recorded public members. They are undocumented, but removing them is a
  breaking change to the record.
- **Priority:** low, because the code works and changes to paging are
  rare.
- **Effort:** large, because it removes recorded public members.

## Modules that need no changes

130 of 160 modules. Modules marked † only gain an export or a moved helper
from a refactor above.

| Package | Modules |
|---|---|
| top level | `__init__.py`, `twin.py` |
| `adapters` | `__init__.py`†, `base.py`, `converter.py`, `dictionary.py`, `dumping.py`, `fields.py`, `libraries.py`, `mismatch.py`, `msgspec.py` (read only; tests need msgspec), `parsing.py`, `pydantic.py`, `registry.py`, `stdlib.py`, `structure.py` |
| `auth` | all seven |
| `binding` | `__init__.py`, `argument.py`, `declaration.py`, `plan.py`, `resolve.py` |
| `cache` | all six |
| `clients` | `__init__.py`, `options.py` |
| `codecs` | all seven |
| `components` | `__init__.py`, `resource.py`, `async_resource.py` |
| `engine` | `__init__.py`, `attempts.py`, `bodies.py`, `drivers.py`, `entries.py`, `failures.py`, `log.py`, `observers.py`, `parts.py`, `renewal.py`, `reply.py`, `steps.py` |
| `errors` | all nine |
| `messages` | `__init__.py`†, `addresses.py`†, `async_stream.py`, `headers.py`, `lines.py`, `media.py`, `method.py`, `options.py`, `origins.py`, `response.py`, `result.py`, `segments.py`, `stream.py`, `template.py`, `text.py` |
| `mounts` | all three |
| `operations` | `__init__.py`, `arguments.py`, `async_paged_call.py`, `declarator.py`, `declared.py`, `decorators.py`, `described.py`, `format.py`, `item_page.py`, `options.py`, `paged_call.py`, `plan.py`, `results.py` |
| `pagination` | all four |
| `params` | all seven |
| `ratelimit` | `__init__.py`, `reset.py`, `tracker.py` |
| `retry` | all three |
| `testing` | `__init__.py`, `async_transport.py`, `chunks.py`, `definitions.py`, `inventory.py`, `operation_info.py`, `route.py`, `sent_headers.py`, `transport.py` |
| `transports` | `__init__.py`†, `async_transport.py`, `checks.py`, `log_filter.py`, `sent_cookies.py`, `transport.py` |

Worth saying out loud:

- **The engine is written once.** Retry, deadline, redirect, renewal,
  cache revalidation and signing each live in one module and run in both
  modes because every step is a thunk the driver calls and then awaits if
  needed. Only `engine/drivers.py` (two 20-line loops) is per mode.
- **The per-mode pairs are honest.** Running `endpoint.twin` on each
  awaited file and comparing it with its blocking twin found only mode
  words, names and docstrings in `components/`, `operations/` and
  `messages/stream.py`; `clients/client.py` differs on purpose
  (`check_cache`).
- **`adapters/structure.py` (684 lines) and `binding/hints.py` (395) are
  long but single-purpose.** Each is one walk, and learning `l-877e569b`
  records the suite passing on two wrong versions of `type_hints`.
- **`errors/`, `auth/`, `codecs/` and `params/`** are small, consistent
  and fully used: every name in their `__all__` has a caller.

## Candidates tried and rejected

- Pull the retry decision out of `open_attempts` (`engine/attempts.py:83-110`):
  passed, but adds 17 lines for a matter of taste.
- Move `BaseClient.__init__`'s retry and codec checks into `checks.py`:
  passed, but adds 20 lines; it did reveal the `CODECS` typing gap (B5).
- Move `type_argument` and its helpers from `binding/` into `adapters/`:
  passed, but moves 160 lines across six modules for cohesion alone, and
  renames the modules bug-hunt keys issues by. Item 14 takes the useful
  part.
- Generate Endpoint's own blocking files with `endpoint.twin`: the
  converter refuses `aclose` in `async_httpx.py`, would rename
  `SyncTransport` and `SyncComponent`, and cannot write the paged-call
  protocols. The pairs are per mode on purpose.
- A `failure_class` helper for `engine/attempts.py:92-99` and
  `engine/failures.py:47-49`: passed, +21/-8 for one caller; both already
  share `error_class`.
- One finite-and-non-negative check for `RetryPolicy` and `RetryBudget`:
  passed, but a new module and net +9 lines for two call sites.
- Have `PydanticAdapter.dump_model` call `plain_value`: failed
  `test_adapters.py::test_a_body_whose_pydantic_code_fails_is_an_encoding_error`,
  because the error gains a layer.
- Merge `adapters/fields.fill_type` with `generics.fill_parameters`,
  `binding/generics.open_parameters` with `adapters/generics.names_parameter`,
  or the two `open_members`: probes show different results; they are not
  duplicates.
- Unify `Request.is_replayable` with the redirect's `reads_once`: they
  apply different rules to a seekable file, so merging changes behaviour.
- Share one stream helper between `MockTransport.stream` and
  `AsyncMockTransport.stream`, or merge the HTTPX transports' send bodies:
  about eight lines in an owner-kept per-mode pair.
- Let client `ERRORS` accept `None` to remove two comprehensions: that is
  behaviour (B4), not a refactor.
- Collapse the 13 `operation()` parameters repeated in four places: the
  full signature is public, and `tests/test_core.py` guards the copies.
- A `MODE` attribute instead of three ways of asking the mode: it would
  reserve a new name in every SDK.
- Drop `BaseComponent.attach`: failed
  `test_binding.py::test_bind_copies_a_component_with_an_init_of_its_own`.
- Split the Pydantic dataclass handling out of `adapters/structure.py`:
  needs constants moved across four modules only to reorganise.
- Shared helpers for repeated one-line error messages across adapters, the
  two `same_segment` try blocks, or the "declared on a function" checks:
  each is one or a few lines with different messages.

## Suggested order

1. **Item 1**, then **item 2**: both edit `clients/client.py`, the
   `CLIENT_NAMES` list and the public-interface record, so one record
   regeneration covers both.
2. **Item 4**, before anyone fixes CONTRACT-0082, so that fix lands once.
3. **Item 9**, then **item 7**: both edit `engine/exchange.py`; renaming
   first keeps the larger diff clean.
4. **Item 8**, then **item 3**: both edit `components/base.py` (and item 3
   also `clients/base.py`, which item 1 touched), so do them one after
   another, not in parallel.
5. **Item 11**, then fix bug B1 in `cache/keys.py`: the wider type is what
   shows that reader.
6. **Items 5, 6 and 16** together: all three edit `testing/router.py`.
7. **Items 13 and 14** together: both edit the `adapters` exports.
8. **Items 10, 12 and 15** at any time; each stands alone.
9. **Item 17** last, if at all: it moves `pages.py` around after item 7
   has taken `headers_without` out of it.

No two items conflict in intent; the order only avoids editing the same
lines twice.

## Bugs and missing features

Not refactors. Confirmed on `29f9be5` unless marked.

| # | What | Where |
|---|---|---|
| B1 | With a cache set, a bytes query value crashes the call: `json.dumps` cannot write bytes. Without a cache the call works. | `cache/keys.py:29-31` |
| B2 | A blocking client given an awaited `refresh` and no transport leaves its `httpx2.Client` open. Item 1 removes it. | `clients/base.py:206-223` |
| B3 | `ErrorRule` leaves out `None`, which components and operations accept and document, so mypy and pyright reject `ERRORS = {404: None}`. | `errors/rules.py:47-50` |
| B4 | A client's `ERRORS = {404: None}` is refused, while a component's or operation's is accepted, so a client subclass cannot undo an inherited mapping. Owner to decide. | `clients/base.py:153`, `errors/rules.py` |
| B5 | `CODECS` values of `None` switch a codec off at run time, but `ClassVar[Mapping[str, Codec]]` rejects them in both type checkers. Untested and undocumented. | `clients/base.py:121`, `187` |
| B6 | `paginate(..., limit=0)` yields the first page, then raises "stopped after 0 page(s)"; the limit is not checked. Same for `page_limit`. | `pagination/guard.py:23-50` |
| B7 | `type_argument` handles a quoted argument differently from an unquoted one: `"Annotated[T, m]"` loses its metadata, and a name nested inside, as in `list["Card"]`, is not resolved, so `StdlibAdapter` returns plain dicts. | `binding/generics.py:104-114` |
| B8 | A `RuntimeError` from a Pydantic model's own code escapes `PydanticAdapter.encode` raw, where `StdlibAdapter` raises `RequestEncodingError`. | `adapters/pydantic.py:145-147` |
| B9 | The HTTPX transports annotate `timeout: float | None` but accept `httpx2.Timeout` and tuples at run time, so mypy rejects a working call. | `transports/httpx.py:71`, `async_httpx.py:70` |
| B10 | Not re-run here: the adoption review found that a deadline does not cap a slowly trickling body, and that `on_response` does not run when a request fails. | `local/endpoint/adoptions/01-corvid-freight.md` |
