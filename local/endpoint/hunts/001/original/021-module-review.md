# 021: Module review of `endpoint`

Plan made on 2026-12-23 from one report per module. Nothing has been fixed.
The reports in [021-module-review/modules](021-module-review/modules) hold the
evidence, the code of each fix and its test. **Where a report has a `Correction`,
it replaces the `Fix`.** This file says what to do, in which order.

## 1. Result

- **Modules:** 141 reviewed, none skipped. The 19 `__init__.py` files that only
  re-export names were left out. See [progress.md](021-module-review/progress.md).
- **Findings:** 287 reported: 218 confirmed, 68 revised, 1 rejected
  (messages.query-05, not worth changing). Of the 286 left, none are high,
  24 are medium and 262 are low.
- **Problems found in another module:** 53. 45 are covered by a finding,
  7 became findings of their own and 1 is rejected. See
  [elsewhere.md](021-module-review/elsewhere.md).
- **In this plan:** 293 findings, in 13 phases or deferred, and 27 decisions.

Reviewed code: commit `b8d7a13` with the `adapters/dumping.py` change that
`e69ba45` holds.

**What was tested.** Code fixes were tried alone, then together with the other
fixes of their group: the full suite on Python 3.12 and 3.14, ruff, mypy and
pyright. **All the fixes together have never been run.** Expect to merge by hand where two groups
edit one file, and run every check after each phase.

## 2. Medium findings

Nothing is rated high. These are the 25 medium ones.

| ID | Problem | Phase |
|---|---|---|
| [engine.hops-03](021-module-review/modules/engine.hops.md) | Nothing checks that a second expiry renews again | 1 |
| [engine.requests-04](021-module-review/modules/engine.requests.md) | No test shows that another origin gets no default query or client credential | 1 |
| [auth.basic-02](021-module-review/modules/auth.basic.md) | `repr` shows an API key that is used as the username | 2 |
| [cache.sqlite-01](021-module-review/modules/cache.sqlite.md) | `close()` while another thread uses the store crashes Python | 2 |
| [transports.httpx_messages-01](021-module-review/modules/transports.httpx_messages.md) | A client's own `params` replace the whole query of every request | 2 |
| [transports.sent_cookies-01](021-module-review/modules/transports.sent_cookies.md) | Cookies given to a transport go to every host, links and redirects included | 2 |
| [engine.requests-03](021-module-review/modules/engine.requests.md) | A client's `Content-Type` header replaces the body's own type, so uploads break | 3 |
| [messages.addresses-01](021-module-review/modules/messages.addresses.md) | The query of a relative path is read as part of the path | 3 |
| [messages.template-02](021-module-review/modules/messages.template.md) | A placeholder in a declared path's query lets a value add parameters | 3 |
| [messages.async_stream-01](021-module-review/modules/messages.async_stream.md) | A break out of the loop closes the stream, so the rest cannot be read | 4 |
| [messages.response-01](021-module-review/modules/messages.response.md) | `links` misreads valid `Link` headers, so a page walk can stop early or go to the wrong page | 4 |
| [messages.stream-01](021-module-review/modules/messages.stream.md) | A read after a break returns an empty body with no error | 4 |
| [codecs.csv_codec-01](021-module-review/modules/codecs.csv_codec.md) | A cell with no text form is sent as its Python `repr` | 5 |
| [codecs.csv_codec-02](021-module-review/modules/codecs.csv_codec.md) | A short row gives `None`, though every value is said to be text | 5 |
| [codecs.csv_codec-03](021-module-review/modules/codecs.csv_codec.md) | A list of models fails when the first one leaves out an optional field | 5 |
| [codecs.form_codec-01](021-module-review/modules/codecs.form_codec.md) | The class docstring says Rails reads `parent[0]` as a list, and it does not | 5 |
| [adapters.structure-01](021-module-review/modules/adapters.structure.md) | A union does not look behind an alias, `NewType` or `Annotated` | 6 |
| [adapters.structure-04](021-module-review/modules/adapters.structure.md) | Mapping keys are never built | 6 |
| [adapters.structure-06](021-module-review/modules/adapters.structure.md) | Nested tagged unions take exponential time on valid data | 6 |
| [clients.checks-01](021-module-review/modules/clients.checks.md) | A coroutine function is accepted where nothing will await it | 7 |
| [params.body-01](021-module-review/modules/params.body.md) | `Body(FORM_MEDIA)` silently sends JSON | 8 |
| [testing.inventory-E1](021-module-review/modules/testing.inventory.md) | Two mounts that differ only in fixed values count as one call | 8 |
| [testing.router-01](021-module-review/modules/testing.router.md) | The mock accepts requests the real transport cannot send | 9 |
| [engine.bodies-02](021-module-review/modules/engine.bodies.md) | A model's `bytes` field in a multipart body is not sent as a file | 11 |
| [operations.paged_call-01](021-module-review/modules/operations.paged_call.md) | Pyright on Python 3.13 and later rejects `.items()` on a `Result[Page]` listing | 11 |

## 3. Decisions

Each changes the public API, documented behavior or a design. **The owner accepted every recommendation on 2026-12-23**, so the answer column is what to build.

| # | Question | Accepted answer | Findings |
|---|---|---|---|
| D1 | Build proposal 022 (component unification) before phase 1? | Yes. It is approved, it renames classes across 71 files, and new tests would otherwise be written with names that are about to go. Phase 8 needs it. Once these phases start, its line references go stale. | clients.base-02, mounts.* |
| D2 | Should a cookie given to `HTTPXTransport(cookies=...)` stay on the client's own site? | Yes, for clients Endpoint makes, and not for lent ones. Other credentials already stay. It adds a public field to `Request`. A "no" documents today's behavior. | transports.sent_cookies-01 |
| D3 | What should a `{placeholder}` in the query part of a path do? | Refuse it, in declared paths and in relative `request` paths, and point to `Query` or `params=`. The tested fix refuses it only in declared paths and sends it as plain text in `request` paths. Refusing in both is a small change that has not been tested. | messages.template-02, messages.addresses-01 |
| D4 | Should `break` leave a stream open, so the rest can be read? Should a read after closing partway always raise? | Yes to the first: the connection then stays in use until `close()` or the end of the `with` block. Leave the second as it is, since nobody has written a fix. | messages.stream-01, messages.async_stream-01, testing.transport-01 |
| D5 | Should every adapter refuse NaN and infinity? | Yes. `encode` already promises valid JSON, and msgspec silently sends `null`. It breaks a server that accepts the bare words, and msgspec bodies that contain a null encode about ten times slower. | adapters.dictionary-01, stdlib-01, pydantic-05, msgspec-04 |
| D6 | Send Pydantic dataclasses the way Pydantic models are sent? | Yes. Aliases are dropped today and a default can replace the value. As with models, a `SecretStr` field would then be sent as `**********`, where today it raises an error. | adapters.pydantic-02, adapters.libraries-01 |
| D7 | Refuse a CSV row that is too short, or keep `None` and document it? | Refuse it, as a row that is too long is refused. This breaks files that drop trailing empty cells or end with a footer line. | codecs.csv_codec-02 |
| D8 | Should CSV write `true`/`false` and refuse lists, as queries and forms do? | Yes. | codecs.csv_codec-01 |
| D9 | Should the type of an uploaded or non-JSON body win over the client's `Content-Type` header? | Yes. | engine.requests-03 |
| D10 | Is it enough to document that a `bytes` field in a model is not sent as a file? | Yes, for now. Sending it as one needs a new adapter method. | engine.bodies-02 |
| D11 | May a blocking client refuse an async `refresh`, `apply` or observer when it is created? | Yes. None of them can work there. | clients.checks-01 |
| D12 | May `Body` refuse a wire name, so that `Body("application/json")` is an error? | Yes. The alternative makes the first argument the media type, which changes the signature. | params.body-01 |
| D13 | May `check_errors` become a public name in `endpoint.errors`? | Yes. Components and operations need it, and the layers allow no private place. | components.base-01, operations.base-02 |
| D14 | Remove the unused `overrides` parameter of the public `status_error`? | Yes. | errors.rules-02 |
| D15 | Resolve a relative next link against the page that gave it? | Yes, as RFC 3986 says. The guide documents the opposite today. | operations.pages-E1 |
| D16 | Allow one covariant `TypeVar` for `Result`, and check types for Python 3.14 in CI? | Yes. CI checks only 3.12, so it cannot see this error. | operations.paged_call-01 |
| D17 | Accept that `.items()` on a listing declared `-> None` is no longer a type error? | Yes. | operations.paged_call-02 |
| D18 | Build the keys of a mapping as their declared type, and refuse a `NamedTuple`, in the default adapter? | Yes. A key type with number values, such as `dict[Literal[1, 2], X]`, then raises. | adapters.structure-03, adapters.structure-04 |
| D19 | Should an operation that returns a `NewType` of `str` give the raw text, as `-> str` does? | Yes. | adapters.fields-01 |
| D20 | Document that a long `Decimal` is rounded, or read exact decimals? | Document it. | adapters.parsing-01 |
| D21 | Raise `ConfigurationError` for an adapter with no `convert`, as the engine does? | Yes. One existing test changes. | adapters.registry-01 |
| D22 | Give link relations in lower case? | Yes. They are compared without case in the RFC. | messages.response-01 |
| D23 | Should `RequestOptions` refuse a bad time limit when it is built? | Yes. | messages.options-01 |
| D24 | Fill in a `PathTemplate`'s `params` when they are left out, or make them required? | Fill them in. The signature stays. | messages.template-03 |
| D25 | Support form data escaped in a charset other than UTF-8? | No. Raise an error instead of losing the letters. | codecs.form_codec-02 |
| D26 | Is documenting the required Expat version enough against malicious XML? | Yes. Refusing at the DOCTYPE costs a second pass over each response. | codecs.xml_builder-01 |
| D27 | Should `twin` refuse code that it would silently rename? | Yes. | twin-01 |

## 4. Conflicts, and what was chosen

| Conflict | Chosen | Why |
|---|---|---|
| Three fixes for values that skip `query_scalar`: engine.requests-01, -02, clients.base-04 | One line in `encode_query` for names, one `encode_params` helper for the rest | Also covers names in declared operations, which the first fix missed |
| engine.exchange-01 and engine.hops-01 | One check in `exchange` that compares the cache key with the request that was answered | Fixes both |
| messages.lines-E1, messages.response-04 and messages.text-01 | messages.text-01, catching `ValueError` | The narrower forms still let one error out |
| messages.response-01 and -02 | The corrected pattern of -01 | The pattern in -02 breaks a URL that holds `<` |
| messages.stream-02 and messages.stream-E1 | The combined code under -E1 | The simpler form raises an old cancellation again |
| messages.addresses-01 and messages.template-02 | See D3 | They treat the same path in two ways |
| mounts.decorators-01 and -E1 | One `check_called` in `binding/declaration.py` | Covers mounts and operations, and bare `@operation` too |
| operations.base-02 and components.base-01 | `check_errors` moves to `errors/rules.py` | `components` and `operations` may not import `clients` |
| operations.paged_call-01: new module, or `Result` covariant | `Result` covariant | No new module, and two overloads stay as they are |
| adapters.libraries-02 and -03 | -02 first, then -03 without a cache | Same speed for dictionaries, nothing kept in memory |
| transports.checks-01 and clients.checks-02 | Two separate checks | `transports` sits below `clients` and cannot import from it |
| clients.base-02, mounts.* and proposal 022 | 022 first | It is approved and removes or renames the same code |

## 5. Phases

Run them in order. Most phases add to the same few test files, so only phase 10
is safe beside another. After each phase, from `endpoint/`:

```
pytest                                   # on 3.12 and 3.14
ruff check src tests examples scripts
mypy
pyright
```

Add each finding's test first and see it fail, except for the tests-only phases.
"Model" is the cheapest tier that should manage the phase.


### Phase 1: Tests that guard credentials

- **Model:** Sonnet
- **Depends on:** none
- **Parallel:** no
- **Files:** `tests/`
- Tests only. They pass on today's code and protect the later phases.

| ID | Severity | Type | Finding |
|---|---|---|---|
| [engine.hops-03](021-module-review/modules/engine.hops.md) | medium | test | Nothing checks that a second expiry renews again |
| [engine.requests-04](021-module-review/modules/engine.requests.md) | medium | test | No test shows that another origin gets no default query or client credential |
| [messages.origins-02](021-module-review/modules/messages.origins.md) | low | test | No test fails if same_origin ignores the scheme |
| [components.base-04](021-module-review/modules/components.base.md) | low | test | Nothing tests that `request` on a component with its own `HOST` sends credentials |
| [operations.base-04](021-module-review/modules/operations.base.md) | low | test | Nothing in `tests` checks `auth=` on an operation |
| [auth.api_key-03](021-module-review/modules/auth.api_key.md) | low | test | Nothing tests which URL query names count |

### Phase 2: Transports, credentials and the SQLite cache

- **Model:** Opus
- **Depends on:** none
- **Parallel:** no
- **Files:** `docs/guides/authentication.md`, `src/endpoint/auth/api_key.py`, `src/endpoint/auth/basic.py`, `src/endpoint/auth/bearer.py`, `src/endpoint/cache/sqlite.py`, `src/endpoint/engine/call.py`, `src/endpoint/messages/origins.py`, `src/endpoint/messages/request.py`, `src/endpoint/transports/async_httpx.py`, `src/endpoint/transports/checks.py`, `src/endpoint/transports/httpx.py`, `src/endpoint/transports/httpx_messages.py`, `src/endpoint/transports/sent_cookies.py`, `tests/public_interface.txt` and the tests each report names
- **Decisions:** D2
- Start with transports.httpx_messages-01, the most harmful problem found. Use the corrected fix: the first one breaks `base_url`.
- messages.origins-01 before transports.httpx_messages-03. Use its corrected pattern: the first one prints a password that is hidden today.
- auth.basic-01 and auth.api_key-02 edit the same `Raises` sections.
- D2: build the code fix described in the `Correction` of transports.sent_cookies-01, for clients Endpoint makes only. It comes last.

| ID | Severity | Type | Finding |
|---|---|---|---|
| [messages.origins-01](021-module-review/modules/messages.origins.md) | low | bug | hide_credentials shows the password of some malformed URLs |
| [transports.httpx_messages-01](021-module-review/modules/transports.httpx_messages.md) | medium | bug | A client's own `params` replace the whole query of every request |
| [transports.httpx_messages-02](021-module-review/modules/transports.httpx_messages.md) | low | bug | A wrong `Content-Length` header lets a raw `h11` error escape |
| [transports.httpx_messages-03](021-module-review/modules/transports.httpx_messages.md) | low | bug | The refusal of a bad URL can quote part of its password |
| [transports.sent_cookies-01](021-module-review/modules/transports.sent_cookies.md) | medium | contract | Cookies given to a transport go to every host, links and redirects included |
| [transports.sent_cookies-02](021-module-review/modules/transports.sent_cookies.md) | low | bug | A server can remove a cookie the caller gave |
| [transports.checks-01](021-module-review/modules/transports.checks.md) | low | bug | A transport class passed instead of an instance is accepted |
| [cache.sqlite-01](021-module-review/modules/cache.sqlite.md) | medium | bug | `close()` while another thread uses the store crashes Python |
| [cache.sqlite-02](021-module-review/modules/cache.sqlite.md) | low | bug | A failed commit leaves the transaction open and locks other processes out |
| [auth.basic-01](021-module-review/modules/auth.basic.md) | low | bug | A credential that is not text is sent as something else |
| [auth.basic-02](021-module-review/modules/auth.basic.md) | medium | bug | `repr` shows an API key that is used as the username |
| [auth.api_key-01](021-module-review/modules/auth.api_key.md) | low | bug | A query key is sent beside a parameter of the same name |
| [auth.api_key-02](021-module-review/modules/auth.api_key.md) | low | contract | Construction errors are not documented |

### Phase 3: Query values, paths and request headers

- **Model:** Opus
- **Depends on:** none
- **Parallel:** no
- **Files:** `src/endpoint/engine/requests.py`, `src/endpoint/messages/__init__.py`, `src/endpoint/messages/addresses.py`, `src/endpoint/messages/options.py`, `src/endpoint/messages/query.py`, `src/endpoint/messages/request.py`, `src/endpoint/messages/template.py` and the tests each report names
- **Decisions:** D3, D9, D23
- messages.query-01, then engine.requests-02, then engine.requests-01. In another order an integer flag that is sent correctly today is split into its bits.
- engine.requests-01 owns the shared `encode_params` helper in `messages/query.py`. Its code is under clients.base-04, which uses it in phase 7.
- D3: also refuse a placeholder in the query of a relative `request` or `url_for` path. This part is new: write its test, and check that a complete URL and a followed link holding `{` still work.
- messages.addresses-01 before -02. The new message of messages.template-02 also needs `hide_credentials`.

| ID | Severity | Type | Finding |
|---|---|---|---|
| [messages.query-01](021-module-review/modules/messages.query.md) | low | bug | An enum flag is sent as its separate bits, dropped, or fails |
| [messages.query-02](021-module-review/modules/messages.query.md) | low | bug | A mapping's keys are written as Python text |
| [engine.requests-01](021-module-review/modules/engine.requests.md) | low | bug | `options.params` values reach the URL as their Python `repr` |
| [engine.requests-02](021-module-review/modules/engine.requests.md) | low | bug | An enum member used as a parameter name is sent as `Op.GTE` |
| [engine.requests-03](021-module-review/modules/engine.requests.md) | medium | bug | A client's `Content-Type` header replaces the body's own type, so uploads break |
| [messages.addresses-01](021-module-review/modules/messages.addresses.md) | medium | bug | The query of a relative path is read as part of the path |
| [messages.addresses-02](021-module-review/modules/messages.addresses.md) | low | bug | A malformed placeholder in a complete URL is sent as text |
| [messages.addresses-03](021-module-review/modules/messages.addresses.md) | low | bug | The unknown-placeholder error shows a URL's password |
| [messages.template-01](021-module-review/modules/messages.template.md) | low | bug | Path errors show a URL's password and query |
| [messages.template-02](021-module-review/modules/messages.template.md) | medium | bug | A placeholder in a declared path's query lets a value add parameters |
| [messages.request-02](021-module-review/modules/messages.request.md) | low | bug | `with_headers` drops a header whose value is `None` instead of refusing it |
| [messages.options-01](021-module-review/modules/messages.options.md) | low | bug | Per-call time limits are not checked |

### Phase 4: Responses, streams and redirects

- **Model:** Opus
- **Depends on:** none
- **Parallel:** no
- **Files:** `src/endpoint/engine/attempts.py`, `src/endpoint/engine/bodies.py`, `src/endpoint/engine/exchange.py`, `src/endpoint/engine/failures.py`, `src/endpoint/engine/hops.py`, `src/endpoint/engine/parts.py`, `src/endpoint/messages/async_stream.py`, `src/endpoint/messages/lines.py`, `src/endpoint/messages/response.py`, `src/endpoint/messages/stream.py`, `src/endpoint/messages/text.py` and the tests each report names
- **Decisions:** D4, D22
- messages.stream-01 before -02 and -E1. Take the combined code under messages.stream-E1, which does not raise an old cancellation again.
- engine.exchange-01 also fixes engine.hops-01, and messages.text-01 fixes messages.response-04. Keep the tests of all four.

| ID | Severity | Type | Finding |
|---|---|---|---|
| [messages.response-01](021-module-review/modules/messages.response.md) | medium | bug | `links` misreads valid `Link` headers, so a page walk can stop early or go to the wrong page |
| [messages.response-02](021-module-review/modules/messages.response.md) | low | performance | A hostile `Link` header makes `links` take seconds (fixed by messages.response-01) |
| [messages.response-03](021-module-review/modules/messages.response.md) | low | bug | An oversized number in a date header raises `OverflowError` |
| [messages.response-04](021-module-review/modules/messages.response.md) | low | bug | `text()` lets a raw error out for some charsets (fixed by messages.text-01) |
| [messages.text-01](021-module-review/modules/messages.text.md) | low | bug | `decode_text` lets a raw `UnicodeError` or `ValueError` escape |
| [messages.lines-01](021-module-review/modules/messages.lines.md) | low | bug | A charset that does not give text leaks a raw exception from iter_lines |
| [messages.lines-02](021-module-review/modules/messages.lines.md) | low | bug | UTF-16 or UTF-32 without a byte order mark: raw UnicodeError on 3.12, and text() reads what iter_lines refuses |
| [messages.media-E1](021-module-review/modules/messages.media.md) | low | elsewhere | An empty `Content-Type` is not treated as unlabelled |
| [messages.stream-01](021-module-review/modules/messages.stream.md) | medium | bug | A read after a break returns an empty body with no error |
| [messages.stream-02](021-module-review/modules/messages.stream.md) | low | bug | A second read after a failed read returns an empty body |
| [messages.stream-E1](021-module-review/modules/messages.stream.md) | low | elsewhere | A second awaited read after a failed read returns an empty body |
| [messages.async_stream-01](021-module-review/modules/messages.async_stream.md) | medium | bug | A break out of the loop closes the stream, so the rest cannot be read |
| [engine.exchange-01](021-module-review/modules/engine.exchange.md) | low | bug | After a redirect, a 304 can return the body of another URL |
| [engine.exchange-02](021-module-review/modules/engine.exchange.md) | low | bug | A 304's `Content-Type` and `Content-Length` replace those of the stored body |
| [engine.hops-01](021-module-review/modules/engine.hops.md) | low | bug | A response fetched after a renewal is cached under the refused credential's key (fixed by engine.exchange-01) |
| [engine.hops-02](021-module-review/modules/engine.hops.md) | low | bug | A redirect to a bad port raises `RequestValidationError` after the request was sent |
| [engine.attempts-01](021-module-review/modules/engine.attempts.md) | low | bug | A deadline that cuts short the reading of a rejected stream raises `EndpointTimeoutError` |
| [engine.failures-01](021-module-review/modules/engine.failures.md) | low | bug | A rejected response can no longer be copied or pickled |
| [engine.bodies-01](021-module-review/modules/engine.bodies.md) | low | bug | A codec that does not write UTF-8 for a `text/` type leaks `UnicodeDecodeError` |
| [engine.parts-01](021-module-review/modules/engine.parts.md) | low | bug | A `bytearray` or `memoryview` in a multipart tuple raises a raw `AttributeError` |

### Phase 5: Codecs

- **Model:** Sonnet
- **Depends on:** 4
- **Parallel:** no
- **Files:** `docs/guides/models.md`, `src/endpoint/codecs/base.py`, `src/endpoint/codecs/csv_codec.py`, `src/endpoint/codecs/form_codec.py`, `src/endpoint/codecs/xml_builder.py`, `src/endpoint/codecs/xml_codec.py` and the tests each report names
- **Decisions:** D7, D8, D25, D26
- Contracts are here too, because they edit the same lines as the bugs.
- The CSV fixes overlap. Write `encode` and `decode` once with all of them, not one patch after another.
- codecs.form_codec-02: use the corrected fix. The first one garbles text that is read correctly today.

| ID | Severity | Type | Finding |
|---|---|---|---|
| [codecs.csv_codec-01](021-module-review/modules/codecs.csv_codec.md) | medium | bug | A cell with no text form is sent as its Python `repr` |
| [codecs.csv_codec-02](021-module-review/modules/codecs.csv_codec.md) | medium | bug | A short row gives `None`, though every value is said to be text |
| [codecs.csv_codec-03](021-module-review/modules/codecs.csv_codec.md) | medium | bug | A list of models fails when the first one leaves out an optional field |
| [codecs.csv_codec-04](021-module-review/modules/codecs.csv_codec.md) | low | contract | A body that is not a list gives a confusing error, or an empty body |
| [codecs.csv_codec-05](021-module-review/modules/codecs.csv_codec.md) | low | contract | A lone surrogate escapes as `UnicodeEncodeError` |
| [codecs.csv_codec-06](021-module-review/modules/codecs.csv_codec.md) | low | bug | A column named twice silently loses its first values |
| [codecs.csv_codec-07](021-module-review/modules/codecs.csv_codec.md) | low | bug | A quote that is never closed swallows the rest of the file |
| [codecs.csv_codec-08](021-module-review/modules/codecs.csv_codec.md) | low | test | Tests miss a long row after the first, and a list row |
| [codecs.form_codec-01](021-module-review/modules/codecs.form_codec.md) | medium | contract | The class docstring says Rails reads `parent[0]` as a list, and it does not |
| [codecs.form_codec-02](021-module-review/modules/codecs.form_codec.md) | low | bug | `decode` replaces escaped bytes with U+FFFD and ignores the charset for them |
| [codecs.form_codec-03](021-module-review/modules/codecs.form_codec.md) | low | contract | `encode` lets `UnicodeEncodeError` out |
| [codecs.form_codec-04](021-module-review/modules/codecs.form_codec.md) | low | contract | `encode` refuses a mapping and says it must be a mapping |
| [codecs.xml_codec-01](021-module-review/modules/codecs.xml_codec.md) | low | bug | A charset Python knows but Expat does not makes a valid XML body fail |
| [codecs.xml_codec-02](021-module-review/modules/codecs.xml_codec.md) | low | bug | Two attributes with the same local name lose one value |
| [codecs.xml_codec-04](021-module-review/modules/codecs.xml_codec.md) | low | contract | `lists="entry"` is accepted and does nothing |
| [codecs.xml_builder-01](021-module-review/modules/codecs.xml_builder.md) | low | contract | The `doctype` docstring says entities are not expanded, but they are |
| [codecs.base-01](021-module-review/modules/codecs.base.md) | low | contract | `Codec.encode` does not say a `text/` codec must return UTF-8 |

### Phase 6: Adapters

- **Model:** Opus
- **Depends on:** none
- **Parallel:** no
- **Files:** `docs/guides/models.md`, `src/endpoint/adapters/dictionary.py`, `src/endpoint/adapters/fields.py`, `src/endpoint/adapters/generics.py`, `src/endpoint/adapters/libraries.py`, `src/endpoint/adapters/msgspec.py`, `src/endpoint/adapters/pydantic.py`, `src/endpoint/adapters/registry.py`, `src/endpoint/adapters/stdlib.py`, `src/endpoint/adapters/structure.py`, `src/endpoint/binding/generics.py`, `tests/test_adapters.py` and the tests each report names
- **Decisions:** D5, D6, D18, D19, D21
- Two steps that share no source files: first generics, fields and structure, then the four adapters and the registry.
- adapters.generics-01, -02, -05, then -03 with its corrected `binding/generics.py`. adapters.generics-01 must catch the four errors listed under binding.generics-01.
- adapters.fields-01 before or with adapters.structure-01, then -06. In the combined loop the `NewType` branch comes first.
- adapters.pydantic-02 and adapters.libraries-01 only work together.

| ID | Severity | Type | Finding |
|---|---|---|---|
| [adapters.generics-01](021-module-review/modules/adapters.generics.md) | low | bug | A type argument written as text in a base class is never resolved |
| [adapters.generics-02](021-module-review/modules/adapters.generics.md) | low | bug | A parameter passed through a generic Pydantic subclass is lost |
| [adapters.generics-03](021-module-review/modules/adapters.generics.md) | low | contract | A class's own parameter defaults are ignored |
| [adapters.generics-04](021-module-review/modules/adapters.generics.md) | low | bug | A default that names an earlier parameter is not filled |
| [adapters.generics-05](021-module-review/modules/adapters.generics.md) | low | bug | A variadic parameter shifts the arguments of those after it |
| [binding.generics-01](021-module-review/modules/binding.generics.md) | low | bug | `type_argument` lets a raw `AttributeError` escape for a dotted name |
| [adapters.fields-01](021-module-review/modules/adapters.fields.md) | low | bug | `open_alias` stops at a `NewType` |
| [adapters.fields-02](021-module-review/modules/adapters.fields.md) | low | bug | Some annotations that cannot be resolved escape raw, or pass unchecked |
| [adapters.fields-03](021-module-review/modules/adapters.fields.md) | low | bug | A `*Ts` parameter takes only its first argument |
| [adapters.fields-04](021-module-review/modules/adapters.fields.md) | low | bug | A type parameter's default is ignored unless the class is subclassed |
| [adapters.structure-01](021-module-review/modules/adapters.structure.md) | medium | bug | A union does not look behind an alias, `NewType` or `Annotated` |
| [adapters.structure-02](021-module-review/modules/adapters.structure.md) | low | bug | `NewType` and `Final` types are returned unbuilt |
| [adapters.structure-03](021-module-review/modules/adapters.structure.md) | low | bug | Some containers are returned unbuilt or as the wrong type |
| [adapters.structure-04](021-module-review/modules/adapters.structure.md) | medium | contract | Mapping keys are never built |
| [adapters.structure-05](021-module-review/modules/adapters.structure.md) | low | bug | Ordinary errors from `__post_init__` escape raw |
| [adapters.structure-06](021-module-review/modules/adapters.structure.md) | medium | performance | Nested tagged unions take exponential time on valid data |
| [adapters.pydantic-01](021-module-review/modules/adapters.pydantic.md) | low | bug | A union is validated in the order another union was first seen in |
| [adapters.pydantic-02](021-module-review/modules/adapters.pydantic.md) | low | bug | A Pydantic dataclass is sent without its aliases |
| [adapters.pydantic-03](021-module-review/modules/adapters.pydantic.md) | low | contract | A type Pydantic cannot build raises a raw Pydantic error |
| [adapters.pydantic-04](021-module-review/modules/adapters.pydantic.md) | low | bug | Bad text inside a top-level `Json` is reported as a body that is not JSON |
| [adapters.pydantic-05](021-module-review/modules/adapters.pydantic.md) | low | bug | NaN and infinity are sent as invalid JSON |
| [adapters.pydantic-06](021-module-review/modules/adapters.pydantic.md) | low | bug | A very deeply nested request body raises a bare `RecursionError` |
| [adapters.msgspec-01](021-module-review/modules/adapters.msgspec.md) | low | bug | A body that is not UTF-8 raises a bare `UnicodeDecodeError` on msgspec below 0.23 |
| [adapters.msgspec-02](021-module-review/modules/adapters.msgspec.md) | low | bug | A type msgspec cannot build raises a raw `TypeError` or `NameError` after the request |
| [adapters.msgspec-03](021-module-review/modules/adapters.msgspec.md) | low | bug | `convert` lets a `RecursionError` escape |
| [adapters.msgspec-04](021-module-review/modules/adapters.msgspec.md) | low | bug | A NaN or infinite float is sent as `null` |
| [adapters.msgspec-05](021-module-review/modules/adapters.msgspec.md) | low | bug | A body with a UTF-8 byte order mark is refused when a type is declared |
| [adapters.msgspec-E1](021-module-review/modules/adapters.msgspec.md) | low | elsewhere | `PydanticAdapter` refuses a byte order mark when a type is declared |
| [adapters.stdlib-01](021-module-review/modules/adapters.stdlib.md) | low | bug | A NaN or infinite float is sent as invalid JSON |
| [adapters.stdlib-02](021-module-review/modules/adapters.stdlib.md) | low | bug | A very deeply nested request body raises a bare `RecursionError` |
| [adapters.dictionary-01](021-module-review/modules/adapters.dictionary.md) | low | bug | A NaN or infinite float is sent as invalid JSON |
| [adapters.dictionary-02](021-module-review/modules/adapters.dictionary.md) | low | bug | A very deeply nested request body raises a bare `RecursionError` |
| [adapters.libraries-01](021-module-review/modules/adapters.libraries.md) | low | bug | AdapterRegistry sends a Pydantic dataclass to StdlibAdapter, which silently drops aliased values |
| [adapters.libraries-02](021-module-review/modules/adapters.libraries.md) | low | bug | AdapterRegistry.encode raises a bare RecursionError for a circular or deeply nested body |
| [adapters.registry-01](021-module-review/modules/adapters.registry.md) | low | contract | An adapter with no `convert()` raises the wrong error class in the registry |
| [adapters.registry-02](021-module-review/modules/adapters.registry.md) | low | contract | A body that mixes libraries raises `DefinitionError` naming `<class 'list'>` |

### Phase 7: Client and component settings

- **Model:** Sonnet
- **Depends on:** 2, 3
- **Parallel:** no
- **Files:** `src/endpoint/clients/base.py`, `src/endpoint/clients/checks.py`, `src/endpoint/clients/client.py`, `src/endpoint/components/base.py`, `src/endpoint/errors/__init__.py`, `src/endpoint/errors/rules.py`, `tests/test_renewal.py` and the tests each report names
- **Decisions:** D11, D13
- clients.checks-03 needs messages.origins-01 (phase 2), or its message prints a password.
- clients.base-04 needs `encode_params` (phase 3).
- In clients.checks-02, `check_cache` runs before the new check.
- components.base-02 still accepts `https://` as a `HOST`, which the client refuses. Say so in its docstring or move the host check beside `check_errors`.

| ID | Severity | Type | Finding |
|---|---|---|---|
| [components.base-01](021-module-review/modules/components.base.md) | low | bug | A component's `ERRORS` is not checked |
| [components.base-02](021-module-review/modules/components.base.md) | low | bug | A component's `HOST` is not checked |
| [clients.checks-01](021-module-review/modules/clients.checks.md) | medium | bug | A coroutine function is accepted where nothing will await it |
| [clients.checks-02](021-module-review/modules/clients.checks.md) | low | bug | `cache=`, `retry=` and `CODECS` values are not checked |
| [clients.checks-03](021-module-review/modules/clients.checks.md) | low | bug | `check_host` accepts a bad port and stray spaces |
| [clients.base-01](021-module-review/modules/clients.base.md) | low | bug | A `CODECS` key with a parameter never matches, and case can undo an override |
| [clients.base-03](021-module-review/modules/clients.base.md) | low | bug | `host=""` silently uses the class's `HOST` |
| [clients.base-04](021-module-review/modules/clients.base.md) | low | bug | Client `params=` and `QUERY_PARAMS` reach the URL as their Python `repr` |
| [clients.base-05](021-module-review/modules/clients.base.md) | low | bug | `ADAPTER` set to an instance raises a bare `TypeError` |

### Phase 8: Declarations and mounts

- **Model:** Sonnet
- **Depends on:** 6, 7, proposal 022
- **Parallel:** no
- **Files:** `src/endpoint/binding/__init__.py`, `src/endpoint/binding/declaration.py`, `src/endpoint/binding/hints.py`, `src/endpoint/binding/resolve.py`, `src/endpoint/mounts/decorators.py`, `src/endpoint/mounts/mount.py`, `src/endpoint/operations/arguments.py`, `src/endpoint/operations/awaited.py`, `src/endpoint/operations/base.py`, `src/endpoint/operations/blocking.py`, `src/endpoint/operations/declarator.py`, `src/endpoint/operations/pages.py`, `src/endpoint/params/base.py`, `src/endpoint/params/body.py`, `src/endpoint/testing/inventory.py` and the tests each report names
- **Decisions:** D12, D13
- operations.base-02 needs components.base-01 (phase 7).
- binding.hints-02 and -04 edit one expression. Keep `unwrap(fn)`.
- After proposal 022, mounts.decorators-01 covers `@mount` in place of `@namespace` and `@resource`, and mounts.mount-01 parses the path into the field that 022 adds.
- testing.inventory-E1 must not change `Operation.call_key`, which is public.

| ID | Severity | Type | Finding |
|---|---|---|---|
| [binding.hints-01](021-module-review/modules/binding.hints.md) | low | bug | On 3.14, a name not yet assigned in an enclosing function raises a bare `ValueError` |
| [binding.hints-02](021-module-review/modules/binding.hints.md) | low | bug | A decorated operation is resolved in the wrapper's module |
| [binding.hints-03](021-module-review/modules/binding.hints.md) | low | bug | The fallback forgets the function's own type parameters |
| [binding.hints-04](021-module-review/modules/binding.hints.md) | low | bug | On 3.14, the fallback loses types declared in the component's body |
| [binding.resolve-01](021-module-review/modules/binding.resolve.md) | low | bug | A default for request options is accepted and then ignored |
| [binding.resolve-02](021-module-review/modules/binding.resolve.md) | low | bug | A second request-options parameter silently replaces the first |
| [operations.base-01](021-module-review/modules/operations.base.md) | low | bug | A lower-case method on a declared operation is never cached or redirected |
| [operations.base-02](021-module-review/modules/operations.base.md) | low | bug | `errors=` on an operation is not checked |
| [operations.base-03](021-module-review/modules/operations.base.md) | low | bug | A walk sends an iterator header with the first page only |
| [operations.arguments-01](021-module-review/modules/operations.arguments.md) | low | bug | `Query(spread=True, send_none=True)` sends the Python parameter name |
| [operations.arguments-02](021-module-review/modules/operations.arguments.md) | low | bug | Spreading `bytes` lets a raw `JSONDecodeError` escape |
| [operations.blocking-01](021-module-review/modules/operations.blocking.md) | low | bug | A bound call reports a signature that still has `self` |
| [operations.pages-02](021-module-review/modules/operations.pages.md) | low | bug | An `items` property that fails is reported as missing, and its error is lost |
| [testing.inventory-E1](021-module-review/modules/testing.inventory.md) | medium | elsewhere | Two mounts that differ only in fixed values count as one call |
| [mounts.decorators-01](021-module-review/modules/mounts.decorators.md) | low | bug | `@namespace` without parentheses silently makes a method |
| [mounts.mount-01](021-module-review/modules/mounts.mount.md) | low | contract | A malformed mount path is not refused until first use |
| [mounts.mount-02](021-module-review/modules/mounts.mount.md) | low | bug | A `type` alias of a component is called "not a Namespace or Resource" |
| [params.base-01](021-module-review/modules/params.base.md) | low | bug | A bare `Param` marker fails with an empty `NotImplementedError` |
| [params.body-01](021-module-review/modules/params.body.md) | medium | contract | `Body(FORM_MEDIA)` silently sends JSON |

### Phase 9: Test tools, retry and rate limits

- **Model:** Sonnet
- **Depends on:** 4, 8
- **Parallel:** no
- **Files:** `src/endpoint/ratelimit/reading.py`, `src/endpoint/ratelimit/reset.py`, `src/endpoint/retry/budget.py`, `src/endpoint/testing/async_transport.py`, `src/endpoint/testing/manifest.py`, `src/endpoint/testing/router.py`, `src/endpoint/testing/sendable.py`, `src/endpoint/testing/sent_headers.py`, `src/endpoint/testing/transport.py` and the tests each report names
- **Decisions:** D4
- testing.transport-01 depends on the stream changes of phase 4 and on D4.
- testing.router-01 goes in a new `testing/sendable.py`. Use the corrected fix. The first one still accepted 49 of 951 requests that the real transport refuses.

| ID | Severity | Type | Finding |
|---|---|---|---|
| [testing.router-01](021-module-review/modules/testing.router.md) | medium | bug | The mock accepts requests the real transport cannot send |
| [testing.router-02](021-module-review/modules/testing.router.md) | low | bug | Recorded headers are case-sensitive, so a "not sent" assertion passes wrongly |
| [testing.router-03](021-module-review/modules/testing.router.md) | low | bug | A route that names a host hides the scripted answer |
| [testing.router-04](021-module-review/modules/testing.router.md) | low | contract | A fallback's response carries no request |
| [testing.transport-01](021-module-review/modules/testing.transport.md) | low | bug | A closed mock stream can still be read |
| [testing.manifest-01](021-module-review/modules/testing.manifest.md) | low | bug | A manifest's declared content type is ignored |
| [retry.budget-01](021-module-review/modules/retry.budget.md) | low | bug | Ten successes do not earn back one retry |
| [ratelimit.reading-01](021-module-review/modules/ratelimit.reading.md) | low | bug | A reading with no limit prints as `9/None requests remaining` |
| [ratelimit.reset-01](021-module-review/modules/ratelimit.reset.md) | low | bug | A fraction of a second is cut off, so the wait ends too early |

### Phase 10: The `twin` generator

- **Model:** Sonnet
- **Depends on:** none
- **Parallel:** with any other phase
- **Files:** `src/endpoint/twin.py` and the tests each report names
- **Decisions:** D27
- Touches only `twin.py` and `tests/test_twin.py`. Leave the changelog entry to the phase it runs beside.

| ID | Severity | Type | Finding |
|---|---|---|---|
| [twin-01](021-module-review/modules/twin.md) | low | bug | Strings, parameters and fields ending `_async` are silently renamed |
| [twin-02](021-module-review/modules/twin.md) | low | bug | Awaited-only library names pass through and the twin fails when run |
| [twin-03](021-module-review/modules/twin.md) | low | bug | `asyncio` under another name is not refused |
| [twin-04](021-module-review/modules/twin.md) | low | bug | `typing.Awaitable[int]` becomes `typing.int` |
| [twin-05](021-module-review/modules/twin.md) | low | bug | A source with a byte order mark is refused as invalid Python |
| [twin-06](021-module-review/modules/twin.md) | low | test | Several rewrite and file guarantees have no test |

### Phase 11: Contracts and boundaries

- **Model:** Sonnet
- **Depends on:** 1 to 9
- **Parallel:** no
- **Files:** `.github/workflows/ci.yml`, `docs/guides/models.md`, `docs/guides/pagination.md`, `docs/operations.md`, `docs/reference.md`, `src/endpoint/adapters/converter.py`, `src/endpoint/adapters/dumping.py`, `src/endpoint/adapters/libraries.py`, `src/endpoint/adapters/msgspec.py`, `src/endpoint/adapters/parsing.py`, `src/endpoint/auth/none.py`, `src/endpoint/auth/renewable.py`, `src/endpoint/binding/resolve.py`, `src/endpoint/cache/cache.py`, `src/endpoint/components/base.py`, `src/endpoint/engine/bodies.py`, `src/endpoint/engine/observers.py`, `src/endpoint/errors/configuration.py`, `src/endpoint/errors/request.py`, `src/endpoint/errors/response.py`, `src/endpoint/errors/transport.py`, `src/endpoint/messages/addresses.py`, `src/endpoint/messages/options.py`, `src/endpoint/messages/query.py`, `src/endpoint/messages/request.py`, `src/endpoint/messages/result.py`, `src/endpoint/messages/segments.py`, `src/endpoint/messages/stream.py`, `src/endpoint/messages/template.py`, `src/endpoint/operations/async_paged_call.py`, `src/endpoint/operations/base.py`, `src/endpoint/operations/paged_call.py`, `src/endpoint/operations/pages.py`, `src/endpoint/pagination/walk.py`, `src/endpoint/params/base.py`, `src/endpoint/params/body.py`, `src/endpoint/params/query.py`, `src/endpoint/retry/policy.py`, `src/endpoint/transports/httpx_messages.py` and the tests each report names
- **Decisions:** D10, D15, D16, D17, D20, D24
- The first ones, up to adapters.dumping-01, and transports.httpx_messages-04 change code or messages. The rest are wording only, which Haiku can do.
- operations.paged_call-01: make `Result` covariant in `messages/result.py`. The new `held.py` module is not needed.
- operations.paged_call-01 before -02. operations.pages-01 and -E1 edit the same docstring and guide.
- Also run `python-coding`'s documentation linter (`lint_docs.py`), which no verifier ran on every wording change.

| ID | Severity | Type | Finding |
|---|---|---|---|
| [operations.paged_call-01](021-module-review/modules/operations.paged_call.md) | medium | contract | Pyright on Python 3.13 and later rejects `.items()` on a `Result[Page]` listing |
| [operations.paged_call-02](021-module-review/modules/operations.paged_call.md) | low | contract | `.items()` is rejected for a page annotated `\| None` |
| [operations.paged_call-03](021-module-review/modules/operations.paged_call.md) | low | contract | `pages` does not say a failing `next_page` raises `PaginationError` |
| [operations.pages-01](021-module-review/modules/operations.pages.md) | low | contract | A walk that follows a link drops `options.params`, and the guide says it keeps them |
| [operations.pages-E1](021-module-review/modules/operations.pages.md) | low | elsewhere | A relative next link is resolved against the first page, not the page that gave it |
| [messages.segments-01](021-module-review/modules/messages.segments.md) | low | contract | `same_segment` calls values alike that are written differently |
| [messages.segments-02](021-module-review/modules/messages.segments.md) | low | contract | A refused value for a fixed parameter does not name the parameter |
| [components.base-03](021-module-review/modules/components.base.md) | low | contract | `bind` gives an unnamed error for a refused value of a fixed name |
| [messages.template-03](021-module-review/modules/messages.template.md) | low | contract | A template built directly has no placeholders |
| [binding.resolve-03](021-module-review/modules/binding.resolve.md) | low | contract | The two-marker error does not name the operation or parameter |
| [adapters.libraries-04](021-module-review/modules/adapters.libraries.md) | low | contract | The advice tells a registry user to use the registry |
| [adapters.dumping-01](021-module-review/modules/adapters.dumping.md) | low | contract | A PydanticAdapter client is told that StdlibAdapter cannot write the value |
| [engine.bodies-02](021-module-review/modules/engine.bodies.md) | medium | contract | A model's `bytes` field in a multipart body is not sent as a file |
| [engine.observers-01](021-module-review/modules/engine.observers.md) | low | contract | `on_request` is also called for the resend after a renewal |
| [engine.renewal-E1](021-module-review/modules/engine.renewal.md) | low | elsewhere | A `TransportError` from `refresh` is retried and need not reach the caller |
| [messages.stream-08](021-module-review/modules/messages.stream.md) | low | contract | The public `closed` attribute is not documented |
| [messages.query-04](021-module-review/modules/messages.query.md) | low | contract | Nothing says that `style` is ignored inside a mapping |
| [messages.addresses-04](021-module-review/modules/messages.addresses.md) | low | contract | The docstring leaves out DefinitionError |
| [messages.template-04](021-module-review/modules/messages.template.md) | low | contract | The module docstring says a template is parsed only once |
| [messages.template-05](021-module-review/modules/messages.template.md) | low | contract | PARAM_PATTERN's docstring promises Python identifiers |
| [messages.request-01](021-module-review/modules/messages.request.md) | low | contract | `Request.url` can hold a query, and its docstring says it never does |
| [messages.request-03](021-module-review/modules/messages.request.md) | low | contract | `is_idempotent` says it covers the whole request, but reads only the method |
| [messages.request-04](021-module-review/modules/messages.request.md) | low | contract | `Request.timeout` does not say it may be infinite |
| [messages.request-05](021-module-review/modules/messages.request.md) | low | contract | Two docstrings name things that are not there |
| [messages.options-02](021-module-review/modules/messages.options.md) | low | contract | `idempotency_key` docstring says `None` always generates a key |
| [errors.configuration-01](021-module-review/modules/errors.configuration.md) | low | contract | `DefinitionError` docstring leaves out the `bind` errors |
| [errors.request-01](021-module-review/modules/errors.request.md) | low | contract | `RequestError` says it covers sending, but a failed send is not one |
| [errors.response-01](021-module-review/modules/errors.response.md) | low | contract | `ResponseValidationError` docstring leaves out `unwrap` failures |
| [errors.transport-01](021-module-review/modules/errors.transport.md) | low | contract | `TransportError` docstring says no response arrived and the cause is always kept |
| [auth.none-01](021-module-review/modules/auth.none.md) | low | contract | The docstring offers `NoAuth` for operations, where it sends the credential |
| [cache.cache-01](021-module-review/modules/cache.cache.md) | low | contract | The protocol does not say what `ttl=None` means, the only value the client passes |
| [binding.resolve-04](021-module-review/modules/binding.resolve.md) | low | contract | The inference rule is pointed to in the wrong place and misstated |
| [params.base-02](021-module-review/modules/params.base.md) | low | contract | `encoder` is documented as per item, but `Path` and `Header` pass it the whole value |
| [params.body-02](021-module-review/modules/params.body.md) | low | contract | Docstring says multipart sends the value "as files" |
| [params.header-E1](021-module-review/modules/params.header.md) | low | elsewhere | `Param.alias` docstring is false for `Header` |
| [pagination.walk-01](021-module-review/modules/pagination.walk.md) | low | contract | The docstring does not say that a link back to `first` fetches it again |
| [retry.policy-01](021-module-review/modules/retry.policy.md) | low | contract | `should_retry` returning False does not stop a rate limit read from another status |
| [retry.policy-02](021-module-review/modules/retry.policy.md) | low | contract | `statuses` is missing from the class docstring |
| [adapters.converter-01](021-module-review/modules/adapters.converter.md) | low | contract | `convert` promises text is read as the declared scalar, and two shipped adapters do not do it |
| [adapters.msgspec-08](021-module-review/modules/adapters.msgspec.md) | low | contract | The models guide says a dataclass field holding `None` is omitted |
| [adapters.parsing-01](021-module-review/modules/adapters.parsing.md) | low | contract | A long `Decimal` sent as a JSON number is rounded, and no page says so |
| [transports.httpx_messages-04](021-module-review/modules/transports.httpx_messages.md) | low | contract | A transport that made and closed its own client says to lend it an open one |

### Phase 12: Remaining test gaps

- **Model:** Sonnet
- **Depends on:** 1 to 11
- **Parallel:** no
- **Files:** `tests/`
- Tests only. Each closes a mutation that the suite misses today, so confirm that the new test fails on that mutation.
- Split by directory if one run is too long.

96 findings:

| Report | Findings |
|---|---|
| [adapters.dictionary](021-module-review/modules/adapters.dictionary.md) | -03 |
| [adapters.dumping](021-module-review/modules/adapters.dumping.md) | -02 |
| [adapters.fields](021-module-review/modules/adapters.fields.md) | -06 |
| [adapters.generics](021-module-review/modules/adapters.generics.md) | -06, -07, -08, -09, -10 |
| [adapters.libraries](021-module-review/modules/adapters.libraries.md) | -05, -06 |
| [adapters.msgspec](021-module-review/modules/adapters.msgspec.md) | -06, -07 |
| [adapters.parsing](021-module-review/modules/adapters.parsing.md) | -02 |
| [adapters.pydantic](021-module-review/modules/adapters.pydantic.md) | -07 |
| [adapters.registry](021-module-review/modules/adapters.registry.md) | -03, -04 |
| [adapters.stdlib](021-module-review/modules/adapters.stdlib.md) | -03 |
| [adapters.structure](021-module-review/modules/adapters.structure.md) | -08 |
| [auth.basic](021-module-review/modules/auth.basic.md) | -03 |
| [auth.bearer](021-module-review/modules/auth.bearer.md) | -01 |
| [binding.generics](021-module-review/modules/binding.generics.md) | -02 |
| [binding.hints](021-module-review/modules/binding.hints.md) | -05 |
| [binding.plan](021-module-review/modules/binding.plan.md) | -01 |
| [binding.resolve](021-module-review/modules/binding.resolve.md) | -05 |
| [cache.async_cache](021-module-review/modules/cache.async_cache.md) | -01 |
| [cache.sqlite](021-module-review/modules/cache.sqlite.md) | -03 |
| [clients.async_client](021-module-review/modules/clients.async_client.md) | -01 |
| [clients.base](021-module-review/modules/clients.base.md) | -06, -07 |
| [clients.checks](021-module-review/modules/clients.checks.md) | -04 |
| [codecs.registry](021-module-review/modules/codecs.registry.md) | -01, -02 |
| [codecs.xml_builder](021-module-review/modules/codecs.xml_builder.md) | -02 |
| [codecs.xml_codec](021-module-review/modules/codecs.xml_codec.md) | -05 |
| [components.base](021-module-review/modules/components.base.md) | -05, -06 |
| [components.component](021-module-review/modules/components.component.md) | -01 |
| [engine.bodies](021-module-review/modules/engine.bodies.md) | -03 |
| [engine.drivers](021-module-review/modules/engine.drivers.md) | -01 |
| [engine.exchange](021-module-review/modules/engine.exchange.md) | -03 |
| [engine.failures](021-module-review/modules/engine.failures.md) | -02 |
| [engine.hops](021-module-review/modules/engine.hops.md) | -04, -05 |
| [engine.parts](021-module-review/modules/engine.parts.md) | -02 |
| [engine.renewal](021-module-review/modules/engine.renewal.md) | -01 |
| [engine.requests](021-module-review/modules/engine.requests.md) | -05 |
| [engine.responses](021-module-review/modules/engine.responses.md) | -01 |
| [errors.rules](021-module-review/modules/errors.rules.md) | -01 |
| [errors.status](021-module-review/modules/errors.status.md) | -01 |
| [messages.addresses](021-module-review/modules/messages.addresses.md) | -05 |
| [messages.async_stream](021-module-review/modules/messages.async_stream.md) | -02, -03, -04 |
| [messages.lines](021-module-review/modules/messages.lines.md) | -03 |
| [messages.media](021-module-review/modules/messages.media.md) | -01 |
| [messages.options](021-module-review/modules/messages.options.md) | -03 |
| [messages.query](021-module-review/modules/messages.query.md) | -03 |
| [messages.request](021-module-review/modules/messages.request.md) | -06 |
| [messages.response](021-module-review/modules/messages.response.md) | -05 |
| [messages.segments](021-module-review/modules/messages.segments.md) | -03, -04 |
| [messages.stream](021-module-review/modules/messages.stream.md) | -03, -04, -05, -06, -07 |
| [messages.template](021-module-review/modules/messages.template.md) | -06 |
| [messages.text](021-module-review/modules/messages.text.md) | -02 |
| [mounts.mount](021-module-review/modules/mounts.mount.md) | -03 |
| [operations.arguments](021-module-review/modules/operations.arguments.md) | -03 |
| [operations.base](021-module-review/modules/operations.base.md) | -05 |
| [operations.declarator](021-module-review/modules/operations.declarator.md) | -01 |
| [operations.item_page](021-module-review/modules/operations.item_page.md) | -01 |
| [operations.paged_call](021-module-review/modules/operations.paged_call.md) | -04 |
| [operations.pages](021-module-review/modules/operations.pages.md) | -03 |
| [operations.results](021-module-review/modules/operations.results.md) | -01 |
| [pagination.async_walk](021-module-review/modules/pagination.async_walk.md) | -01 |
| [pagination.walk](021-module-review/modules/pagination.walk.md) | -02, -03 |
| [params.header](021-module-review/modules/params.header.md) | -01 |
| [params.location](021-module-review/modules/params.location.md) | -01 |
| [params.query](021-module-review/modules/params.query.md) | -01 |
| [ratelimit.reset](021-module-review/modules/ratelimit.reset.md) | -02 |
| [ratelimit.tracker](021-module-review/modules/ratelimit.tracker.md) | -01 |
| [retry.budget](021-module-review/modules/retry.budget.md) | -02, -03 |
| [retry.policy](021-module-review/modules/retry.policy.md) | -03 |
| [testing.inventory](021-module-review/modules/testing.inventory.md) | -01 |
| [testing.route](021-module-review/modules/testing.route.md) | -01 |
| [testing.router](021-module-review/modules/testing.router.md) | -05 |
| [testing.transport](021-module-review/modules/testing.transport.md) | -02 |
| [transports.async_httpx](021-module-review/modules/transports.async_httpx.md) | -01 |
| [transports.httpx](021-module-review/modules/transports.httpx.md) | -01 |
| [transports.httpx_messages](021-module-review/modules/transports.httpx_messages.md) | -05, -06 |
| [transports.log_filter](021-module-review/modules/transports.log_filter.md) | -01 |

### Phase 13: Simplification and speed

- **Model:** Sonnet
- **Depends on:** 12
- **Parallel:** no
- **Files:** `src/endpoint/adapters/fields.py`, `src/endpoint/adapters/libraries.py`, `src/endpoint/adapters/structure.py`, `src/endpoint/codecs/xml_codec.py`, `src/endpoint/errors/rules.py`, `tests/test_core.py` and the tests each report names
- **Decisions:** D14
- Last, so that every behavior is under test first.
- adapters.libraries-03: skip plain values rather than adding a cache.
- No rename is proposed.

| ID | Severity | Type | Finding |
|---|---|---|---|
| [adapters.structure-07](021-module-review/modules/adapters.structure.md) | low | performance | Plain scalars go through the whole type dispatch |
| [adapters.structure-09](021-module-review/modules/adapters.structure.md) | low | simplicity | The `Required` and `NotRequired` branch is never used |
| [adapters.fields-05](021-module-review/modules/adapters.fields.md) | low | performance | Every object fills every field's type, even for a class with no parameters |
| [adapters.libraries-03](021-module-review/modules/adapters.libraries.md) | low | performance | Choosing the library for a body costs ten times as much as writing it |
| [codecs.xml_codec-03](021-module-review/modules/codecs.xml_codec.md) | low | performance | Every element's full text is joined, then usually thrown away |
| [errors.rules-02](021-module-review/modules/errors.rules.md) | low | simplicity | `status_error` has an `overrides` parameter that only tests use |

## 6. Deferred

| ID | Reason |
|---|---|
| [clients.base-02](021-module-review/modules/clients.base.md) | Phase 1 of proposal 022, which is approved, reserves the same names and `request` on components as well. If 022 is dropped, add this to phase 7. |
| [mounts.decorators-02](021-module-review/modules/mounts.decorators.md) | It tests the path argument of `@resource`, which phase 3 of proposal 022 removes. Write the same test for `@mount` there. If 022 is dropped, add it to phase 12. |

## 7. Not settled by this review

- **Possibly flaky:** `test_a_slow_answer_times_out_and_is_repeated[awaited]`
  failed under load in several runs and passed when run again.
  `test_no_header_text_breaks_reading_a_response` failed once and never again,
  60,000 examples included. The cause of both is unproven.
- **Not tried:** HTTP/2, Emscripten, an Expat older than 2.4.1, and stream reads
  after closing on Linux. Only phase 2's transport fixes ran on httpx2 2.0.0,
  the oldest supported version.
- **Severity by judgement:** the Pydantic dataclass findings (D6) are low because
  no example uses one. If your users do, treat them as medium.
