# Problems found while reviewing another module

Built from the Elsewhere section of each report, where the evidence is.

| ID | Module | Problem | Status | Resolved by |
|---|---|---|---|---|
| adapters.base-E1 | adapters.stdlib (`adapters.dictionary`, `adapters.pydantic` and `adapters.msgspec` behave alike) | A NaN or infinite float is sent as invalid JSON, or silently as null | revised | adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01 |
| adapters.base-E2 | adapters.stdlib (`adapters.dictionary` and `adapters.pydantic` catch the same pair) | A very deeply nested request body raises a bare `RecursionError` | confirmed | adapters.pydantic-06, adapters.stdlib-02, adapters.dictionary-02 |
| adapters.converter-E1 | adapters.msgspec | `MsgspecAdapter.convert` lets a `RecursionError` escape | confirmed | adapters.msgspec-03 |
| adapters.dumping-E1 | adapters.libraries (`value_libraries` and `model_libraries`, used by `adapters.registry`) | AdapterRegistry cannot send a dataclass that holds a Pydantic model or msgspec struct | confirmed | adapters.libraries-04 |
| adapters.dumping-E2 | adapters.pydantic (`PydanticAdapter.dump_model`) | PydanticAdapter drops pydantic aliases when it sends a dataclass | revised | adapters.pydantic-02 |
| adapters.fields-E1 | adapters.generics | A generic base with `*Ts` is filled with one argument | confirmed | adapters.generics-05 |
| adapters.generics-E1 | adapters.fields | A generic dataclass used bare ignores its parameter default | confirmed | adapters.fields-04 |
| adapters.msgspec-E1 | adapters.pydantic | `PydanticAdapter` refuses a byte order mark when a type is declared | confirmed | made a finding, phase 6 |
| adapters.msgspec-E2 | adapters.pydantic | `PydanticAdapter` lets `PydanticSchemaGenerationError` escape | confirmed | adapters.pydantic-03 |
| adapters.parsing-E1 | adapters.pydantic (`adapters.msgspec` behaves alike) | With a response model, Pydantic and msgspec refuse a body that has a byte order mark | confirmed | adapters.msgspec-05 |
| adapters.stdlib-E1 | adapters.pydantic | `PydanticAdapter.encode` writes NaN and lets `RecursionError` escape | confirmed | adapters.pydantic-05, adapters.pydantic-06 |
| adapters.structure-E1 | adapters.fields | `open_alias` does not open a `NewType` | confirmed | adapters.fields-01 |
| adapters.structure-E2 | adapters.parsing | A `Decimal` read from a JSON number loses digits | revised | adapters.parsing-01 |
| auth.base-E1 | clients.checks (`check_auth`) | An `apply` that is async or returns nothing fails with a raw `AttributeError` | confirmed | clients.checks-01 |
| auth.none-E1 | operations.base and components.base (`sends_auth`) | A non-bool `auth=` or `AUTH` is accepted and counts as true | rejected | rejected: type checkers refuse `NoAuth()` there, and the credential stays on the client's own site |
| auth.renewable-E1 | clients.client (or clients.checks) | A blocking client accepts an async `refresh` and fails at the first 401 | confirmed | clients.checks-01 |
| cache.cache-E1 | clients.client (`Client.check_cache`; `BaseClient.check_cache` in clients.base checks nothing) | A cache that is not a cache object is accepted, or fails with a raw error | confirmed | clients.checks-02 |
| codecs.base-E1 | engine.bodies | A codec that does not return UTF-8 for a `text/` type leaks `UnicodeDecodeError` | confirmed | engine.bodies-01 |
| codecs.base-E2 | clients.checks (called from `clients/base.py` lines 157-160) | `CODECS` values are not checked when the client is made | confirmed | clients.checks-02 |
| codecs.base-E3 | codecs.csv_codec (and `codecs.form_codec`) | `CSVCodec.encode` and `FormCodec.encode` leak `UnicodeEncodeError` | confirmed | codecs.csv_codec-05, codecs.form_codec-03 |
| codecs.base-E4 | codecs.csv_codec | `CSVCodec.decode` gives `None` for a missing cell, though every value is said to be text | confirmed | codecs.csv_codec-02 |
| codecs.base-E5 | codecs.form_codec | `FormCodec.decode` silently replaces bad percent-encoded bytes | confirmed | codecs.form_codec-02 |
| codecs.registry-E1 | clients.base (lines 157-160; the check could also live in clients.checks) | A `CODECS` key with a parameter is never matched, with no error | confirmed | clients.base-01 |
| engine.renewal-E1 | auth.renewable | A `TransportError` from `refresh` is retried and need not reach the caller | confirmed | made a finding, phase 11 |
| errors.configuration-E1 | adapters.registry | One fault, an adapter with no `convert()`, raises two different classes | confirmed | adapters.registry-01 |
| errors.pagination-E1 | operations.paged_call | `PagedCall.pages` does not say a failing `next_page` raises `PaginationError` | confirmed | operations.paged_call-03 |
| errors.request-E1 | engine.hops | A redirect to a bad port raises `RequestValidationError` after the request was sent | confirmed | engine.hops-02 |
| errors.request-E2 | adapters.stdlib (`adapters.dictionary` and `adapters.pydantic` catch the same pair) | A very deeply nested JSON body raises a bare `RecursionError` | confirmed | adapters.stdlib-02, adapters.dictionary-02, adapters.pydantic-06 |
| errors.rules-E1 | components.base (and operations.base for `errors=`); the check is `check_errors` in clients.checks | Error maps on a component or an operation are not checked | revised | components.base-01, operations.base-02 |
| errors.transport-E1 | transports.httpx_messages | A wrong `Content-Length` header lets a raw `h11` error escape | confirmed | transports.httpx_messages-02 |
| errors.transport-E2 | engine.attempts | A deadline that cuts short the reading of a rejected stream raises `EndpointTimeoutError` | confirmed | engine.attempts-01 |
| messages.addresses-E1 | messages.template | Path errors from PathTemplate show a URL's password | confirmed | messages.template-01 |
| messages.async_stream-E1 | messages.stream | A blocking stream read after a break returns an empty body with no error | confirmed | messages.stream-01 |
| messages.async_stream-E2 | testing.async_transport (and testing.transport) | A closed mock stream can still be read | confirmed | testing.transport-01 |
| messages.headers-E1 | testing.router | A recorded call's headers are case-sensitive, so a "not sent" assertion can pass wrongly | confirmed | testing.router-02 |
| messages.lines-E1 | messages.text | decode_text leaks a bare UnicodeError | revised | messages.text-01 |
| messages.media-E1 | messages.response | An empty `Content-Type` is not treated as unlabelled | confirmed | made a finding, phase 4 |
| messages.method-E1 | operations.base | A lower-case method on a declared operation is never cached or redirected | confirmed | operations.base-01 |
| messages.options-E1 | engine.requests | `options.params` values reach the URL as their Python `repr` | confirmed | engine.requests-01 |
| messages.options-E2 | operations.pages | A walk that follows a link drops `options.params`, while the guide says it keeps them | confirmed | operations.pages-01 |
| messages.query-E1 | engine.requests | An enum member used as a parameter name is sent as `Op.GTE` | confirmed | engine.requests-02 |
| messages.request-E1 | engine.parts | A `bytearray` or `memoryview` in a multipart tuple raises a raw `AttributeError` | confirmed | engine.parts-01 |
| messages.response-E1 | messages.text | `decode_text` lets a raw error out for some charsets | revised | messages.text-01 |
| messages.segments-E1 | components.base | `bind` gives an unnamed `RequestValidationError` for a refused value of a fixed parameter | confirmed | components.base-03 |
| messages.stream-E1 | messages.async_stream | A second awaited read after a failed read returns an empty body | revised | made a finding, phase 4 |
| mounts.decorators-E1 | operations.decorators (the call is taken by `Declarator.__call__`, operations.declarator) | Bare `@operation.get` silently makes a function too | confirmed | mounts.decorators-01 |
| operations.pages-E1 | operations.base (`page_calls`, line 348; `url_call` in operations.pages then needs its docstring changed, as does the guide) | A relative next link is resolved against the first page, not the page that gave it | confirmed | made a finding, phase 11 |
| params.header-E1 | params.base | `Param.alias` docstring is false for `Header` | confirmed | made a finding, phase 11 |
| params.location-E1 | params.base | A bare `Param()` marker raises an empty `NotImplementedError` | confirmed | params.base-01 |
| params.path-E1 | params.base | `Param.encoder` docstring says it applies to each item, but a path or header encoder gets the whole collection | confirmed | params.base-02 |
| params.query-E1 | operations.arguments | `Query(spread=True, send_none=True)` sends the Python parameter name | confirmed | operations.arguments-01 |
| params.query-E2 | operations.arguments | Spreading `bytes` lets a raw `JSONDecodeError` escape | confirmed | operations.arguments-02 |
| testing.inventory-E1 | operations.base (`BaseOperation.call_key`, and `prepare` where it adds to `runtime.called`) | Two mounts that differ only in fixed values count as one call | confirmed | made a finding, phase 8 |
