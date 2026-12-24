# Findings: endpoint-001

- Hunt: finished
- Scope: `endpoint/src/endpoint`
- Commit: e69ba4588b2f
- Focus: none
- Count: 294 findings: 284 fixed, 1 blocked, 8 stale, 1 rejected

## Before fixing

**Build proposal 022 first.** You accepted this on 2026-12-23. It renames
classes across 71 files that these fixes and their tests also touch. It is
approved and not built: `local/endpoint/tasks/022-component-unification.md`.

Afterwards, check that the 19 findings below still apply, then reopen them with
`findings.py set <file> <IDs> --status open --note none`:

- binding.hints-01, binding.hints-02, binding.hints-03, binding.hints-04, binding.resolve-01, binding.resolve-02
- mounts.decorators-01, mounts.mount-01, mounts.mount-02
- operations.arguments-01, operations.arguments-02, operations.base-01, operations.base-02, operations.base-03, operations.blocking-01, operations.pages-02, operations.base-07
- params.base-01, params.body-01

`clients.base-02` and `mounts.decorators-02` should be gone once 022 is built.
Mark them `stale` if so. If 022 is dropped, reopen all 21.

- `adapters.pydantic-02` and `adapters.libraries-01` only work together. Merge
  them together.
- All fixes together have never been run, so run the full baseline after every
  merge.
- Line numbers in the reports are from the commit above. Proposal 022 will move
  some of them.
- This run was converted from an older format. `original/` holds the reports
  and plan as they were written.

## Questions

For the owner. Write the choice under **Answer**; `recommended` accepts the
recommendation. A finding with no answer is not fixed.

| ID | Question | Answer |
|---|---|---|
| adapters.structure-04 | Build the keys of a mapping as their declared type, and refuse a `NamedTuple`, in the default adapter? Recommended: Yes. A key type with number values, such as `dict[Literal[1, 2], X]`, then raises. | recommended |
| clients.checks-01 | May a blocking client refuse an async `refresh`, `apply` or observer when it is created? Recommended: Yes. None of them can work there. | recommended |
| codecs.csv_codec-01 | Should CSV write `true`/`false` and refuse lists, as queries and forms do? Recommended: Yes. | recommended |
| codecs.csv_codec-02 | Refuse a CSV row that is too short, or keep `None` and document it? Recommended: Refuse it, as a row that is too long is refused. This breaks files that drop trailing empty cells or end with a footer line. | recommended |
| engine.bodies-02 | Is it enough to document that a `bytes` field in a model is not sent as a file? Recommended: Yes, for now. Sending it as one needs a new adapter method. | recommended |
| engine.requests-03 | Should the type of an uploaded or non-JSON body win over the client's `Content-Type` header? Recommended: Yes. | recommended |
| messages.addresses-01 | What should a `{placeholder}` in the query part of a path do? Recommended: Refuse it, in declared paths and in relative `request` paths, and point to `Query` or `params=`. The tested fix refuses it only in declared paths and sends it as plain text in `request` paths. Refusing in both is a small change that has not been tested. | recommended |
| messages.async_stream-01 | Should `break` leave a stream open, so the rest can be read? Should a read after closing partway always raise? Recommended: Yes to the first: the connection then stays in use until `close()` or the end of the `with` block. Leave the second as it is, since nobody has written a fix. | recommended |
| messages.response-01 | Give link relations in lower case? Recommended: Yes. They are compared without case in the RFC. | recommended |
| messages.stream-01 | Should `break` leave a stream open, so the rest can be read? Should a read after closing partway always raise? Recommended: Yes to the first: the connection then stays in use until `close()` or the end of the `with` block. Leave the second as it is, since nobody has written a fix. | recommended |
| messages.template-02 | What should a `{placeholder}` in the query part of a path do? Recommended: Refuse it, in declared paths and in relative `request` paths, and point to `Query` or `params=`. The tested fix refuses it only in declared paths and sends it as plain text in `request` paths. Refusing in both is a small change that has not been tested. | recommended |
| operations.paged_call-01 | Allow one covariant `TypeVar` for `Result`, and check types for Python 3.14 in CI? Recommended: Yes. CI checks only 3.12, so it cannot see this error. | recommended |
| params.body-01 | May `Body` refuse a wire name, so that `Body("application/json")` is an error? Recommended: Yes. The alternative makes the first argument the media type, which changes the signature. | recommended |
| transports.sent_cookies-01 | Should a cookie given to `HTTPXTransport(cookies=...)` stay on the client's own site? Recommended: Yes, for clients Endpoint makes, and not for lent ones. Other credentials already stay. It adds a public field to `Request`. A "no" documents today's behavior. | recommended |
| adapters.dictionary-01 | Should every adapter refuse NaN and infinity? Recommended: Yes. `encode` already promises valid JSON, and msgspec silently sends `null`. It breaks a server that accepts the bare words, and msgspec bodies that contain a null encode about ten times slower. | recommended |
| adapters.fields-01 | Should an operation that returns a `NewType` of `str` give the raw text, as `-> str` does? Recommended: Yes. | recommended |
| adapters.libraries-01 | Send Pydantic dataclasses the way Pydantic models are sent? Recommended: Yes. Aliases are dropped today and a default can replace the value. As with models, a `SecretStr` field would then be sent as `**********`, where today it raises an error. | recommended |
| adapters.msgspec-04 | Should every adapter refuse NaN and infinity? Recommended: Yes. `encode` already promises valid JSON, and msgspec silently sends `null`. It breaks a server that accepts the bare words, and msgspec bodies that contain a null encode about ten times slower. | recommended |
| adapters.parsing-01 | Document that a long `Decimal` is rounded, or read exact decimals? Recommended: Document it. | recommended |
| adapters.pydantic-02 | Send Pydantic dataclasses the way Pydantic models are sent? Recommended: Yes. Aliases are dropped today and a default can replace the value. As with models, a `SecretStr` field would then be sent as `**********`, where today it raises an error. | recommended |
| adapters.pydantic-05 | Should every adapter refuse NaN and infinity? Recommended: Yes. `encode` already promises valid JSON, and msgspec silently sends `null`. It breaks a server that accepts the bare words, and msgspec bodies that contain a null encode about ten times slower. | recommended |
| adapters.registry-01 | Raise `ConfigurationError` for an adapter with no `convert`, as the engine does? Recommended: Yes. One existing test changes. | recommended |
| adapters.stdlib-01 | Should every adapter refuse NaN and infinity? Recommended: Yes. `encode` already promises valid JSON, and msgspec silently sends `null`. It breaks a server that accepts the bare words, and msgspec bodies that contain a null encode about ten times slower. | recommended |
| adapters.structure-03 | Build the keys of a mapping as their declared type, and refuse a `NamedTuple`, in the default adapter? Recommended: Yes. A key type with number values, such as `dict[Literal[1, 2], X]`, then raises. | recommended |
| adapters.structure-09 | The Required/NotRequired branch is reached, against what the finding says: removing it stops conversion for type R = Required[date] in a TypedDict and for convert(v, Required[date]). Keep it and add a test? Recommended: yes, keep the branch and add the test. | yes, keep the branch and add the test |
| codecs.form_codec-02 | Support form data escaped in a charset other than UTF-8? Recommended: No. Raise an error instead of losing the letters. | recommended |
| codecs.xml_builder-01 | Is documenting the required Expat version enough against malicious XML? Recommended: Yes. Refusing at the DOCTYPE costs a second pass over each response. | recommended |
| components.base-01 | May `check_errors` become a public name in `endpoint.errors`? Recommended: Yes. Components and operations need it, and the layers allow no private place. | recommended |
| errors.rules-02 | Remove the unused `overrides` parameter of the public `status_error`? Recommended: Yes. | recommended |
| messages.options-01 | Should `RequestOptions` refuse a bad time limit when it is built? Recommended: Yes. | recommended |
| messages.template-03 | Fill in a `PathTemplate`'s `params` when they are left out, or make them required? Recommended: Fill them in. The signature stays. | recommended |
| operations.base-02 | May `check_errors` become a public name in `endpoint.errors`? Recommended: Yes. Components and operations need it, and the layers allow no private place. | recommended |
| operations.base-06 | Resolve a relative next link against the page that gave it? Recommended: Yes, as RFC 3986 says. The guide documents the opposite today. | recommended |
| operations.paged_call-02 | Accept that `.items()` on a listing declared `-> None` is no longer a type error? Recommended: Yes. | recommended |
| testing.transport-01 | Should `break` leave a stream open, so the rest can be read? Should a read after closing partway always raise? Recommended: Yes to the first: the connection then stays in use until `close()` or the end of the `with` block. Leave the second as it is, since nobody has written a fix. | recommended |
| twin-01 | Should `twin` refuse code that it would silently rename? Recommended: Yes. | recommended |

## Findings

Worst first. Each ID links to the report with the evidence and the fix.

| ID | Finding | Severity | Status | Depends | Commit | Note |
|---|---|---|---|---|---|---|
| [adapters.structure-01](modules/adapters.structure.md) | A union does not look behind an alias, `NewType` or `Annotated` | medium | fixed | adapters.fields-01 | e332194 | none |
| [adapters.structure-04](modules/adapters.structure.md) | Mapping keys are never built | medium | fixed | none | 07205e8 | none |
| [adapters.structure-06](modules/adapters.structure.md) | Nested tagged unions take exponential time on valid data | medium | fixed | adapters.structure-01 | 69cf88c | none |
| [auth.basic-02](modules/auth.basic.md) | `repr` shows an API key that is used as the username | medium | fixed | none | 653d3d4 | none |
| [cache.sqlite-01](modules/cache.sqlite.md) | `close()` while another thread uses the store crashes Python | medium | fixed | none | 5ebc008 | none |
| [clients.checks-01](modules/clients.checks.md) | A coroutine function is accepted where nothing will await it | medium | fixed | none | 0d58f1c | none |
| [codecs.csv_codec-01](modules/codecs.csv_codec.md) | A cell with no text form is sent as its Python `repr` | medium | fixed | none | 437b1f7 | none |
| [codecs.csv_codec-02](modules/codecs.csv_codec.md) | A short row gives `None`, though every value is said to be text | medium | fixed | none | 3fa66b2 | none |
| [codecs.csv_codec-03](modules/codecs.csv_codec.md) | A list of models fails when the first one leaves out an optional field | medium | fixed | none | 0715fdf | none |
| [codecs.form_codec-01](modules/codecs.form_codec.md) | The class docstring says Rails reads `parent[0]` as a list, and it does not | medium | fixed | none | 17a51a5 | none |
| [engine.bodies-02](modules/engine.bodies.md) | A model's `bytes` field in a multipart body is not sent as a file | medium | fixed | none | 47d4e64 | none |
| [engine.hops-03](modules/engine.hops.md) | Nothing checks that a second expiry renews again | medium | fixed | none | f5229ed | none |
| [engine.requests-03](modules/engine.requests.md) | A client's `Content-Type` header replaces the body's own type, so uploads break | medium | fixed | none | 1a635de | none |
| [engine.requests-04](modules/engine.requests.md) | No test shows that another origin gets no default query or client credential | medium | fixed | none | d0bcaed | none |
| [messages.addresses-01](modules/messages.addresses.md) | The query of a relative path is read as part of the path | medium | fixed | none | 56c95ad | none |
| [messages.async_stream-01](modules/messages.async_stream.md) | A break out of the loop closes the stream, so the rest cannot be read | medium | fixed | none | b66be87 | none |
| [messages.response-01](modules/messages.response.md) | `links` misreads valid `Link` headers, so a page walk can stop early or go to the wrong page | medium | fixed | none | bd1108a | none |
| [messages.stream-01](modules/messages.stream.md) | A read after a break returns an empty body with no error | medium | fixed | none | 5569674 | none |
| [messages.template-02](modules/messages.template.md) | A placeholder in a declared path's query lets a value add parameters | medium | fixed | messages.addresses-01 | adcccc3 | none |
| [operations.base-07](modules/operations.base.md) | Two mounts that differ only in fixed values count as one call | medium | fixed | none | fdc76f4 | none |
| [operations.paged_call-01](modules/operations.paged_call.md) | Pyright on Python 3.13 and later rejects `.items()` on a `Result[Page]` listing | medium | fixed | none | 198455c | none |
| [params.body-01](modules/params.body.md) | `Body(FORM_MEDIA)` silently sends JSON | medium | fixed | none | 422fc16 | none |
| [testing.router-01](modules/testing.router.md) | The mock accepts requests the real transport cannot send | medium | fixed | none | 23787c2 | none |
| [transports.httpx_messages-01](modules/transports.httpx_messages.md) | A client's own `params` replace the whole query of every request | medium | fixed | none | 9c5dac5 | none |
| [transports.sent_cookies-01](modules/transports.sent_cookies.md) | Cookies given to a transport go to every host, links and redirects included | medium | fixed | transports.httpx_messages-01, transports.sent_cookies-02 | ac2c9cc | none |
| [adapters.converter-01](modules/adapters.converter.md) | `convert` promises text is read as the declared scalar, and two shipped adapters do not do it | low | fixed | none | 4b00182 | none |
| [adapters.dictionary-01](modules/adapters.dictionary.md) | A NaN or infinite float is sent as invalid JSON | low | fixed | none | fe52120 | none |
| [adapters.dictionary-02](modules/adapters.dictionary.md) | A very deeply nested request body raises a bare `RecursionError` | low | fixed | none | f52906e | none |
| [adapters.dictionary-03](modules/adapters.dictionary.md) | No test checks the bytes `DictAdapter.encode` writes | low | fixed | none | 3ddf3c6 | none |
| [adapters.dumping-01](modules/adapters.dumping.md) | A PydanticAdapter client is told that StdlibAdapter cannot write the value | low | fixed | none | 89bcef3 | none |
| [adapters.dumping-02](modules/adapters.dumping.md) | No test checks datetime, time or set output, or that a dataclass class is refused | low | fixed | none | 2bf8442 | none |
| [adapters.fields-01](modules/adapters.fields.md) | `open_alias` stops at a `NewType` | low | fixed | none | 7883f7b | none |
| [adapters.fields-02](modules/adapters.fields.md) | Some annotations that cannot be resolved escape raw, or pass unchecked | low | fixed | none | ab454d2 | none |
| [adapters.fields-03](modules/adapters.fields.md) | A `*Ts` parameter takes only its first argument | low | fixed | none | 08b18ea | none |
| [adapters.fields-04](modules/adapters.fields.md) | A type parameter's default is ignored unless the class is subclassed | low | fixed | none | d1e33c0 | none |
| [adapters.fields-05](modules/adapters.fields.md) | Every object fills every field's type, even for a class with no parameters | low | fixed | adapters.fields-06 | afdb671 | none |
| [adapters.fields-06](modules/adapters.fields.md) | Nothing checks that a dataclass can name a class declared in its own body | low | fixed | none | 0d21356 | none |
| [adapters.generics-01](modules/adapters.generics.md) | A type argument written as text in a base class is never resolved | low | fixed | none | c4b8457 | none |
| [adapters.generics-02](modules/adapters.generics.md) | A parameter passed through a generic Pydantic subclass is lost | low | fixed | adapters.generics-01 | e9cd2d6 | none |
| [adapters.generics-03](modules/adapters.generics.md) | A class's own parameter defaults are ignored | low | blocked | adapters.generics-05 | none | Failed twice and was reverted. Structs, slots and frozen dataclasses, and dataclasses decoded by Pydantic or msgspec do not record the type they were given, so type_argument returned the wrong model. Try next: apply only a mounted component's own default, in fill_response, and keep raising for instances |
| [adapters.generics-04](modules/adapters.generics.md) | A default that names an earlier parameter is not filled | low | fixed | none | 8cf7109 | none |
| [adapters.generics-05](modules/adapters.generics.md) | A variadic parameter shifts the arguments of those after it | low | fixed | adapters.generics-02 | ade2cd8 | none |
| [adapters.generics-06](modules/adapters.generics.md) | No test that a written argument beats a default | low | fixed | none | bf2319c | none |
| [adapters.generics-07](modules/adapters.generics.md) | No test that filling keeps Annotated metadata | low | fixed | none | b525943 | none |
| [adapters.generics-08](modules/adapters.generics.md) | No test of the UnionType rebuild on Python 3.12 | low | fixed | none | 96e74f5 | none |
| [adapters.generics-09](modules/adapters.generics.md) | No test that unchanged annotations are returned as they are | low | stale | none | none | Removing the early return now fails 15 tests, among them test_a_final_field_is_built_into_its_type (checked at 179ec98 on 3.12 and 3.14). |
| [adapters.generics-10](modules/adapters.generics.md) | No test of a class with a filled base and then a bare one | low | fixed | none | 0c3e50e | none |
| [adapters.libraries-01](modules/adapters.libraries.md) | AdapterRegistry sends a Pydantic dataclass to StdlibAdapter, which silently drops aliased values | low | fixed | adapters.pydantic-02 | 43bcf5a | none |
| [adapters.libraries-02](modules/adapters.libraries.md) | AdapterRegistry.encode raises a bare RecursionError for a circular or deeply nested body | low | fixed | none | 8f62958 | none |
| [adapters.libraries-03](modules/adapters.libraries.md) | Choosing the library for a body costs ten times as much as writing it | low | fixed | adapters.libraries-02, adapters.libraries-05, adapters.libraries-06 | a23dc8b | none |
| [adapters.libraries-04](modules/adapters.libraries.md) | The advice tells a registry user to use the registry | low | fixed | none | 62661a5 | none |
| [adapters.libraries-05](modules/adapters.libraries.md) | No test sends a `type` alias of a model to the registry | low | fixed | none | add4c53 | none |
| [adapters.libraries-06](modules/adapters.libraries.md) | Models in a dict, tuple, set, or after the first item are not tested with the registry | low | fixed | none | 51d2c2c | none |
| [adapters.msgspec-01](modules/adapters.msgspec.md) | A body that is not UTF-8 raises a bare `UnicodeDecodeError` on msgspec below 0.23 | low | fixed | none | 31b6eec | none |
| [adapters.msgspec-02](modules/adapters.msgspec.md) | A type msgspec cannot build raises a raw `TypeError` or `NameError` after the request | low | fixed | none | 809a30e | none |
| [adapters.msgspec-03](modules/adapters.msgspec.md) | `convert` lets a `RecursionError` escape | low | fixed | none | a42ed92 | none |
| [adapters.msgspec-04](modules/adapters.msgspec.md) | A NaN or infinite float is sent as `null` | low | fixed | none | c8795fb | none |
| [adapters.msgspec-05](modules/adapters.msgspec.md) | A body with a UTF-8 byte order mark is refused when a type is declared | low | fixed | none | 967ec13 | none |
| [adapters.msgspec-06](modules/adapters.msgspec.md) | Nothing checks that JSON decoding is strict | low | fixed | none | 35c9494 | none |
| [adapters.msgspec-07](modules/adapters.msgspec.md) | Nothing checks that `encode` maps a `ValueError` | low | stale | none | none | Dropping ValueError from encode now fails test_a_float_json_cannot_hold_is_not_sent_as_null (checked at 179ec98); a lone surrogate gives RequestEncodingError but no test sends one through MsgspecAdapter. |
| [adapters.msgspec-08](modules/adapters.msgspec.md) | The models guide says a dataclass field holding `None` is omitted | low | fixed | none | 1bd6d8b | none |
| [adapters.parsing-01](modules/adapters.parsing.md) | A long `Decimal` sent as a JSON number is rounded, and no page says so | low | fixed | none | 5d052a8 | none |
| [adapters.parsing-02](modules/adapters.parsing.md) | No test checks which encodings are read, which are refused, or that numbers stay floats | low | fixed | none | 8adbaa3 | none |
| [adapters.pydantic-01](modules/adapters.pydantic.md) | A union is validated in the order another union was first seen in | low | fixed | none | 3b16971 | none |
| [adapters.pydantic-02](modules/adapters.pydantic.md) | A Pydantic dataclass is sent without its aliases | low | fixed | none | 0d1d7d7 | none |
| [adapters.pydantic-03](modules/adapters.pydantic.md) | A type Pydantic cannot build raises a raw Pydantic error | low | fixed | none | a37931e | none |
| [adapters.pydantic-04](modules/adapters.pydantic.md) | Bad text inside a top-level `Json` is reported as a body that is not JSON | low | fixed | none | 40d0b40 | none |
| [adapters.pydantic-05](modules/adapters.pydantic.md) | NaN and infinity are sent as invalid JSON | low | fixed | none | 261e607 | none |
| [adapters.pydantic-06](modules/adapters.pydantic.md) | A very deeply nested request body raises a bare `RecursionError` | low | fixed | none | 1b20c22 | none |
| [adapters.pydantic-07](modules/adapters.pydantic.md) | No test checks coercion, the error cause, caching or non-model values | low | fixed | none | 8a955f1 | none |
| [adapters.pydantic-08](modules/adapters.pydantic.md) | `PydanticAdapter` refuses a byte order mark when a type is declared | low | fixed | none | c495dd9 | none |
| [adapters.registry-01](modules/adapters.registry.md) | An adapter with no `convert()` raises the wrong error class in the registry | low | fixed | none | 8cdf146 | none |
| [adapters.registry-02](modules/adapters.registry.md) | A body that mixes libraries raises `DefinitionError` naming `<class 'list'>` | low | fixed | none | bcd9b80 | none |
| [adapters.registry-03](modules/adapters.registry.md) | No test registers two rules | low | fixed | none | c154490 | none |
| [adapters.registry-04](modules/adapters.registry.md) | No test checks that the registry keeps its adapters | low | fixed | none | 69ae6fb | none |
| [adapters.stdlib-01](modules/adapters.stdlib.md) | A NaN or infinite float is sent as invalid JSON | low | fixed | none | f60f1fd | none |
| [adapters.stdlib-02](modules/adapters.stdlib.md) | A very deeply nested request body raises a bare `RecursionError` | low | fixed | none | afd03d0 | none |
| [adapters.stdlib-03](modules/adapters.stdlib.md) | No test checks that a text body is quoted, or that a validation error keeps its cause | low | fixed | none | 4202b82 | none |
| [adapters.structure-02](modules/adapters.structure.md) | `NewType` and `Final` types are returned unbuilt | low | fixed | adapters.fields-01 | ef0224e | Fixed by adapters.fields-01; still add its test |
| [adapters.structure-03](modules/adapters.structure.md) | Some containers are returned unbuilt or as the wrong type | low | fixed | none | aebd5fd | none |
| [adapters.structure-05](modules/adapters.structure.md) | Ordinary errors from `__post_init__` escape raw | low | fixed | none | a1f24ef | none |
| [adapters.structure-07](modules/adapters.structure.md) | Plain scalars go through the whole type dispatch | low | fixed | adapters.structure-08 | 547553f | none |
| [adapters.structure-08](modules/adapters.structure.md) | Several promised behaviors have no test | low | fixed | none | 54e9def | none |
| [adapters.structure-09](modules/adapters.structure.md) | The `Required` and `NotRequired` branch is never used | low | fixed | adapters.structure-08 | d18b7cb | none |
| [auth.api_key-01](modules/auth.api_key.md) | A query key is sent beside a parameter of the same name | low | fixed | none | ef97f98 | none |
| [auth.api_key-02](modules/auth.api_key.md) | Construction errors are not documented | low | fixed | none | 6214a2c | none |
| [auth.api_key-03](modules/auth.api_key.md) | Nothing tests which URL query names count | low | fixed | none | c44f2d6 | none |
| [auth.basic-01](modules/auth.basic.md) | A credential that is not text is sent as something else | low | fixed | none | a52e772 | none |
| [auth.basic-03](modules/auth.basic.md) | Nothing tests a colon in the password or a non-ASCII one | low | fixed | none | aed28ba | none |
| [auth.bearer-01](modules/auth.bearer.md) | Nothing tests a custom scheme | low | fixed | none | b6c25f8 | none |
| [auth.none-01](modules/auth.none.md) | The docstring offers `NoAuth` for operations, where it sends the credential | low | fixed | none | 71ad92e | none |
| [auth.renewable-01](modules/auth.renewable.md) | A `TransportError` from `refresh` is retried and need not reach the caller | low | fixed | none | 61b6ae9 | none |
| [binding.generics-01](modules/binding.generics.md) | `type_argument` lets a raw `AttributeError` escape for a dotted name | low | fixed | none | 5d9f09d | none |
| [binding.generics-02](modules/binding.generics.md) | Nothing tests that a class with two type parameters is refused | low | fixed | none | 674ab2f | none |
| [binding.hints-01](modules/binding.hints.md) | On 3.14, a name not yet assigned in an enclosing function raises a bare `ValueError` | low | fixed | none | 17c456c | none |
| [binding.hints-02](modules/binding.hints.md) | A decorated operation is resolved in the wrapper's module | low | fixed | none | e1a52d1 | none |
| [binding.hints-03](modules/binding.hints.md) | The fallback forgets the function's own type parameters | low | fixed | none | 89f7f94 | none |
| [binding.hints-04](modules/binding.hints.md) | On 3.14, the fallback loses types declared in the component's body | low | fixed | none | f160246 | none |
| [binding.hints-05](modules/binding.hints.md) | Much of the fallback and the receiver check has no test | low | fixed | none | 463b87e | none |
| [binding.plan-01](modules/binding.plan.md) | Nothing tests that only a path argument is left to a bound value | low | fixed | none | 73b7384 | none |
| [binding.resolve-01](modules/binding.resolve.md) | A default for request options is accepted and then ignored | low | fixed | none | fd21f01 | none |
| [binding.resolve-02](modules/binding.resolve.md) | A second request-options parameter silently replaces the first | low | fixed | none | 1745482 | none |
| [binding.resolve-03](modules/binding.resolve.md) | The two-marker error does not name the operation or parameter | low | fixed | none | 2c74252 | none |
| [binding.resolve-04](modules/binding.resolve.md) | The inference rule is pointed to in the wrong place and misstated | low | fixed | none | ced32d8 | none |
| [binding.resolve-05](modules/binding.resolve.md) | Several refusals and marker forms have no test | low | fixed | none | f1dd0d1 | none |
| [cache.async_cache-01](modules/cache.async_cache.md) | Nothing checks that the methods of AsyncCache are awaited | low | fixed | none | 50b0c14 | none |
| [cache.cache-01](modules/cache.cache.md) | The protocol does not say what `ttl=None` means, the only value the client passes | low | fixed | none | a4ec33e | none |
| [cache.sqlite-02](modules/cache.sqlite.md) | A failed commit leaves the transaction open and locks other processes out | low | fixed | none | a8f4b9f | none |
| [cache.sqlite-03](modules/cache.sqlite.md) | Nothing checks that `delete` and `clear` are saved | low | fixed | none | ad61ebd | none |
| [clients.async_client-01](modules/clients.async_client.md) | Nothing tests the client's error map on awaited `request` and `follow` | low | fixed | none | 3e3f380 | none |
| [clients.base-01](modules/clients.base.md) | A `CODECS` key with a parameter never matches, and case can undo an override | low | fixed | none | f93214b | none |
| [clients.base-02](modules/clients.base.md) | A namespace named `request` or `follow` hides the client's method | low | stale | none | none | Proposal 022 (ff2251d) reserves request, follow and close on both clients; un-reserving any of them fails test_the_kept_names_are_every_attribute_there_is |
| [clients.base-03](modules/clients.base.md) | `host=""` silently uses the class's `HOST` | low | fixed | none | b21d4ca | none |
| [clients.base-04](modules/clients.base.md) | Client `params=` and `QUERY_PARAMS` reach the URL as their Python `repr` | low | fixed | engine.requests-01 | 02a43ff | none |
| [clients.base-05](modules/clients.base.md) | `ADAPTER` set to an instance raises a bare `TypeError` | low | fixed | none | 9ac31de | none |
| [clients.base-06](modules/clients.base.md) | Nothing tests that a client's own settings win over the defaults | low | fixed | none | 25e1b4c | none |
| [clients.base-07](modules/clients.base.md) | Nothing tests `bound=` on the client's own URLs | low | fixed | none | 6185480 | none |
| [clients.checks-02](modules/clients.checks.md) | `cache=`, `retry=` and `CODECS` values are not checked | low | fixed | none | 20e8b0f | none |
| [clients.checks-03](modules/clients.checks.md) | `check_host` accepts a bad port and stray spaces | low | fixed | messages.origins-01 | c07d765 | none |
| [clients.checks-04](modules/clients.checks.md) | Three promises of the checks are untested | low | fixed | none | d8dc6ab | none |
| [codecs.base-01](modules/codecs.base.md) | `Codec.encode` does not say a `text/` codec must return UTF-8 | low | fixed | engine.bodies-01 | ea5d6e9 | none |
| [codecs.csv_codec-04](modules/codecs.csv_codec.md) | A body that is not a list gives a confusing error, or an empty body | low | fixed | none | 8f3b6e5 | none |
| [codecs.csv_codec-05](modules/codecs.csv_codec.md) | A lone surrogate escapes as `UnicodeEncodeError` | low | fixed | none | 23fe345 | none |
| [codecs.csv_codec-06](modules/codecs.csv_codec.md) | A column named twice silently loses its first values | low | fixed | none | 49d5428 | none |
| [codecs.csv_codec-07](modules/codecs.csv_codec.md) | A quote that is never closed swallows the rest of the file | low | fixed | none | 8981e7e | none |
| [codecs.csv_codec-08](modules/codecs.csv_codec.md) | Tests miss a long row after the first, and a list row | low | fixed | none | ec875b4 | none |
| [codecs.form_codec-02](modules/codecs.form_codec.md) | `decode` replaces escaped bytes with U+FFFD and ignores the charset for them | low | fixed | none | 460e67e | none |
| [codecs.form_codec-03](modules/codecs.form_codec.md) | `encode` lets `UnicodeEncodeError` out | low | fixed | none | ffe526d | none |
| [codecs.form_codec-04](modules/codecs.form_codec.md) | `encode` refuses a mapping and says it must be a mapping | low | fixed | none | 4dc6fc8 | none |
| [codecs.registry-01](modules/codecs.registry.md) | No test in `tests` checks the order of the codec lookup | low | fixed | none | 9aef276 | none |
| [codecs.registry-02](modules/codecs.registry.md) | Nothing in `tests` checks that `application/csv` has a codec | low | fixed | none | 68b69fe | none |
| [codecs.xml_builder-01](modules/codecs.xml_builder.md) | The `doctype` docstring says entities are not expanded, but they are | low | fixed | none | fc935da | none |
| [codecs.xml_builder-02](modules/codecs.xml_builder.md) | No test refuses a DOCTYPE without an internal subset | low | fixed | none | 8856f96 | none |
| [codecs.xml_codec-01](modules/codecs.xml_codec.md) | A charset Python knows but Expat does not makes a valid XML body fail | low | fixed | none | 1a114a0 | none |
| [codecs.xml_codec-02](modules/codecs.xml_codec.md) | Two attributes with the same local name lose one value | low | fixed | none | 5d6f609 | none |
| [codecs.xml_codec-03](modules/codecs.xml_codec.md) | Every element's full text is joined, then usually thrown away | low | fixed | codecs.xml_codec-05 | fb2a79b | none |
| [codecs.xml_codec-04](modules/codecs.xml_codec.md) | `lists="entry"` is accepted and does nothing | low | fixed | none | 8d01da6 | none |
| [codecs.xml_codec-05](modules/codecs.xml_codec.md) | No test checks attribute namespaces, stripping, or the `ValueError` path | low | fixed | none | 761e54d | none |
| [components.base-01](modules/components.base.md) | A component's `ERRORS` is not checked | low | fixed | none | 76b4f13 | none |
| [components.base-02](modules/components.base.md) | A component's `HOST` is not checked | low | fixed | none | 060642a | none |
| [components.base-03](modules/components.base.md) | `bind` gives an unnamed error for a refused value of a fixed name | low | fixed | none | 1fccb20 | none |
| [components.base-04](modules/components.base.md) | Nothing tests that `request` on a component with its own `HOST` sends credentials | low | fixed | none | 54745ff | none |
| [components.base-05](modules/components.base.md) | Nothing tests that the nearest `HOST`, `AUTH` and `ERRORS` win | low | fixed | none | 3b5edb1 | none |
| [components.base-06](modules/components.base.md) | Nothing tests that a component inherits its base class's `ERRORS` | low | fixed | none | a5a0fb6 | none |
| [components.component-01](modules/components.component.md) | A component's own `request` is barely tested | low | fixed | none | 5dc29a4 | none |
| [engine.attempts-01](modules/engine.attempts.md) | A deadline that cuts short the reading of a rejected stream raises `EndpointTimeoutError` | low | fixed | none | 4a001f2 | none |
| [engine.bodies-01](modules/engine.bodies.md) | A codec that does not write UTF-8 for a `text/` type leaks `UnicodeDecodeError` | low | fixed | none | 06dac4a | none |
| [engine.bodies-03](modules/engine.bodies.md) | No test covers a text body under JSON, a model sent through a codec, or another multipart type | low | fixed | none | 7affca4 | none |
| [engine.drivers-01](modules/engine.drivers.md) | Nothing checks that a blocking client closes the engine when a step is interrupted | low | fixed | none | f2b945d | none |
| [engine.exchange-01](modules/engine.exchange.md) | After a redirect, a 304 can return the body of another URL | low | fixed | none | 877a64f | none |
| [engine.exchange-02](modules/engine.exchange.md) | A 304's `Content-Type` and `Content-Length` replace those of the stored body | low | fixed | none | 0669bd0 | none |
| [engine.exchange-03](modules/engine.exchange.md) | No test covers three rules of revalidation | low | fixed | none | 3c2b4b1 | none |
| [engine.failures-01](modules/engine.failures.md) | A rejected response can no longer be copied or pickled | low | fixed | none | 5cfdc3d | none |
| [engine.failures-02](modules/engine.failures.md) | Error bodies read by a codec are only half tested | low | fixed | none | 5bc2fe1 | none |
| [engine.hops-01](modules/engine.hops.md) | A response fetched after a renewal is cached under the refused credential's key | low | fixed | engine.exchange-01 | 6ee8b0c | Fixed by engine.exchange-01; still add its test |
| [engine.hops-02](modules/engine.hops.md) | A redirect to a bad port raises `RequestValidationError` after the request was sent | low | fixed | none | a4b505c | none |
| [engine.hops-04](modules/engine.hops.md) | Nothing checks that a 303 drops the query and the upload | low | fixed | none | c3b2c3e | none |
| [engine.hops-05](modules/engine.hops.md) | Nothing checks a redirected HEAD, or a 401 the call accepts | low | fixed | none | 7c9e06e | none |
| [engine.observers-01](modules/engine.observers.md) | `on_request` is also called for the resend after a renewal | low | fixed | none | 22afdad | none |
| [engine.parts-01](modules/engine.parts.md) | A `bytearray` or `memoryview` in a multipart tuple raises a raw `AttributeError` | low | fixed | none | 7557777 | none |
| [engine.parts-02](modules/engine.parts.md) | No test covers text content or an over-long file tuple | low | fixed | none | 8c8dce1 | none |
| [engine.renewal-01](modules/engine.renewal.md) | Nothing checks renewal nested through a second client | low | fixed | none | d97668f | none |
| [engine.requests-01](modules/engine.requests.md) | `options.params` values reach the URL as their Python `repr` | low | fixed | engine.requests-02 | 468a15b | none |
| [engine.requests-02](modules/engine.requests.md) | An enum member used as a parameter name is sent as `Op.GTE` | low | fixed | messages.query-01 | ad5e428 | none |
| [engine.requests-05](modules/engine.requests.md) | No test follows a relative link under a host with a path, or a bad link with a password | low | fixed | none | c2979c9 | none |
| [engine.responses-01](modules/engine.responses.md) | No test covers an optional `type` alias, `Optional` on 3.12, or a `null` body for a model that allows it | low | fixed | none | d565c25 | none |
| [errors.configuration-01](modules/errors.configuration.md) | `DefinitionError` docstring leaves out the `bind` errors | low | fixed | none | 9e49d54 | none |
| [errors.request-01](modules/errors.request.md) | `RequestError` says it covers sending, but a failed send is not one | low | fixed | none | f49d3d6 | none |
| [errors.response-01](modules/errors.response.md) | `ResponseValidationError` docstring leaves out `unwrap` failures | low | fixed | none | ee98289 | none |
| [errors.rules-01](modules/errors.rules.md) | The status table is tested against itself | low | fixed | none | b247bdf | none |
| [errors.rules-02](modules/errors.rules.md) | `status_error` has an `overrides` parameter that only tests use | low | fixed | errors.rules-01 | 430aa2e | none |
| [errors.status-01](modules/errors.status.md) | No test checks two promises of `combine_errors` | low | fixed | none | 89a0d23 | none |
| [errors.transport-01](modules/errors.transport.md) | `TransportError` docstring says no response arrived and the cause is always kept | low | fixed | none | cab0715 | none |
| [messages.addresses-02](modules/messages.addresses.md) | A malformed placeholder in a complete URL is sent as text | low | fixed | messages.addresses-01 | e2b3f0b | none |
| [messages.addresses-03](modules/messages.addresses.md) | The unknown-placeholder error shows a URL's password | low | fixed | none | 64ad72e | none |
| [messages.addresses-04](modules/messages.addresses.md) | The docstring leaves out DefinitionError | low | fixed | none | 509513f | none |
| [messages.addresses-05](modules/messages.addresses.md) | Bound values and the scheme check are not tested | low | fixed | none | 200a460 | none |
| [messages.async_stream-02](modules/messages.async_stream.md) | Nothing checks that a failed or cancelled bare loop closes the stream | low | stale | none | none | Already caught by test_a_loop_that_fails_closes_the_stream[awaited-*] and test_an_awaited_read_that_failed_fails_again; both mutations confirmed on 3.12 and 3.14 by a second agent |
| [messages.async_stream-03](modules/messages.async_stream.md) | Nothing checks that closing twice releases once | low | fixed | none | 2eafb7f | none |
| [messages.async_stream-04](modules/messages.async_stream.md) | Nothing checks that leaving the with block closes an unread stream | low | stale | none | none | Already caught by test_a_break_leaves_an_awaited_stream_open_until_the_block_ends and test_an_awaited_stream_left_early_releases_its_connection; mutation confirmed on 3.12 and 3.14 by a second agent |
| [messages.async_stream-05](modules/messages.async_stream.md) | A second awaited read after a failed read returns an empty body | low | fixed | messages.stream-02, messages.async_stream-01 | 15e70aa | none |
| [messages.lines-01](modules/messages.lines.md) | A charset that does not give text leaks a raw exception from iter_lines | low | fixed | none | 666c7b5 | none |
| [messages.lines-02](modules/messages.lines.md) | UTF-16 or UTF-32 without a byte order mark: raw UnicodeError on 3.12, and text() reads what iter_lines refuses | low | fixed | none | 8dcc7ee | none |
| [messages.lines-03](modules/messages.lines.md) | No test drops the byte order mark when the header names UTF-8 | low | fixed | none | 8fa1382 | none |
| [messages.media-01](modules/messages.media.md) | Space before `;` in a media type is not tested | low | fixed | none | 31cf574 | none |
| [messages.options-01](modules/messages.options.md) | Per-call time limits are not checked | low | fixed | none | 5419f05 | none |
| [messages.options-02](modules/messages.options.md) | `idempotency_key` docstring says `None` always generates a key | low | fixed | none | 31e21f8 | none |
| [messages.options-03](modules/messages.options.md) | Nothing checks that the key, headers and params stay out of `repr` | low | fixed | none | 33b780c | none |
| [messages.origins-01](modules/messages.origins.md) | hide_credentials shows the password of some malformed URLs | low | fixed | messages.origins-02 | edb18bf | none |
| [messages.origins-02](modules/messages.origins.md) | No test fails if same_origin ignores the scheme | low | fixed | none | 1f682a1 | none |
| [messages.query-01](modules/messages.query.md) | An enum flag is sent as its separate bits, dropped, or fails | low | fixed | none | 3f8ee37 | none |
| [messages.query-02](modules/messages.query.md) | A mapping's keys are written as Python text | low | fixed | none | b501889 | none |
| [messages.query-03](modules/messages.query.md) | Encoders in mappings, other mapping types and several refusals are not tested | low | fixed | none | 37a9816 | none |
| [messages.query-04](modules/messages.query.md) | Nothing says that `style` is ignored inside a mapping | low | fixed | none | 6728d8c | none |
| [messages.request-01](modules/messages.request.md) | `Request.url` can hold a query, and its docstring says it never does | low | fixed | none | 1b5d427 | none |
| [messages.request-02](modules/messages.request.md) | `with_headers` drops a header whose value is `None` instead of refusing it | low | fixed | none | e7a6050 | none |
| [messages.request-03](modules/messages.request.md) | `is_idempotent` says it covers the whole request, but reads only the method | low | fixed | none | e6989e4 | none |
| [messages.request-04](modules/messages.request.md) | `Request.timeout` does not say it may be infinite | low | fixed | none | 349038f | none |
| [messages.request-05](modules/messages.request.md) | Two docstrings name things that are not there | low | fixed | none | a2621e2 | none |
| [messages.request-06](modules/messages.request.md) | Tests miss who wins in `with_headers`, and which uploads may be repeated | low | fixed | none | 96d796a | none |
| [messages.response-02](modules/messages.response.md) | A hostile `Link` header makes `links` take seconds | low | fixed | messages.response-01 | d983860 | Fixed by messages.response-01; still add its test |
| [messages.response-03](modules/messages.response.md) | An oversized number in a date header raises `OverflowError` | low | fixed | none | 25b6827 | none |
| [messages.response-04](modules/messages.response.md) | `text()` lets a raw error out for some charsets | low | fixed | messages.text-01 | 8f86e63 | Fixed by messages.text-01; still add its test |
| [messages.response-05](modules/messages.response.md) | No test covers a date without a time zone | low | fixed | none | 90aa180 | none |
| [messages.response-06](modules/messages.response.md) | An empty `Content-Type` is not treated as unlabelled | low | fixed | none | 6b9eccd | none |
| [messages.segments-01](modules/messages.segments.md) | `same_segment` calls values alike that are written differently | low | fixed | none | 874683d | none |
| [messages.segments-02](modules/messages.segments.md) | A refused value for a fixed parameter does not name the parameter | low | fixed | none | 08f67fd | none |
| [messages.segments-03](modules/messages.segments.md) | Only `:` of the literal path characters is tested | low | fixed | none | f8e4454 | none |
| [messages.segments-04](modules/messages.segments.md) | Nothing tests what `same_segment` treats as alike | low | fixed | none | 02d3901 | none |
| [messages.stream-02](modules/messages.stream.md) | A second read after a failed read returns an empty body | low | fixed | messages.stream-01 | 8fc5c3b | none |
| [messages.stream-03](modules/messages.stream.md) | Nothing checks that a failed loop closes the stream | low | fixed | none | 9a0836a | none |
| [messages.stream-04](modules/messages.stream.md) | Nothing checks that lines which cannot be read close the stream | low | fixed | none | c7a0b13 | none |
| [messages.stream-05](modules/messages.stream.md) | Nothing checks that read() keeps the status and headers | low | fixed | none | f2885b0 | none |
| [messages.stream-06](modules/messages.stream.md) | Nothing checks that closing twice releases once | low | fixed | none | 3f3d321 | none |
| [messages.stream-07](modules/messages.stream.md) | Nothing checks what leaving the with block does | low | stale | none | none | Mutations 19 and 20 are caught in both modes at d34503d by test_leaving_a_stream_early_closes_it, test_a_break_leaves_a_stream_open_until_the_block_ends and its awaited twin (checked by a second agent). |
| [messages.stream-08](modules/messages.stream.md) | The public `closed` attribute is not documented | low | fixed | none | 77ade46 | none |
| [messages.template-01](modules/messages.template.md) | Path errors show a URL's password and query | low | fixed | none | a3a6048 | none |
| [messages.template-03](modules/messages.template.md) | A template built directly has no placeholders | low | fixed | none | 4f65335 | none |
| [messages.template-04](modules/messages.template.md) | The module docstring says a template is parsed only once | low | fixed | none | ab6e2e4 | none |
| [messages.template-05](modules/messages.template.md) | PARAM_PATTERN's docstring promises Python identifiers | low | fixed | none | e6537cf | none |
| [messages.template-06](modules/messages.template.md) | Name characters, extra slashes and render messages are not tested | low | fixed | none | fc022b8 | none |
| [messages.text-01](modules/messages.text.md) | `decode_text` lets a raw `UnicodeError` or `ValueError` escape | low | fixed | none | 769bcfe | none |
| [messages.text-02](modules/messages.text.md) | No test checks that a charset is matched by codec, not by spelling | low | fixed | none | 135bfcd | none |
| [mounts.decorators-01](modules/mounts.decorators.md) | `@namespace` without parentheses silently makes a method | low | fixed | none | b5a277c | none |
| [mounts.decorators-02](modules/mounts.decorators.md) | A positional `resource` path is not really tested | low | fixed | none | 2f025b6 | Still applies to @mount after proposal 022: ignoring its positional path fails no test. Test-only fix in endpoint/tests/test_binding.py |
| [mounts.mount-01](modules/mounts.mount.md) | A malformed mount path is not refused until first use | low | fixed | none | c13815f | none |
| [mounts.mount-02](modules/mounts.mount.md) | A `type` alias of a component is called "not a Namespace or Resource" | low | fixed | none | 221aaa4 | none |
| [mounts.mount-03](modules/mounts.mount.md) | No test checks what a child mount inherits from a fixed parent | low | fixed | none | 5b0af40 | none |
| [operations.arguments-01](modules/operations.arguments.md) | `Query(spread=True, send_none=True)` sends the Python parameter name | low | fixed | none | 68b3d08 | none |
| [operations.arguments-02](modules/operations.arguments.md) | Spreading `bytes` lets a raw `JSONDecodeError` escape | low | fixed | none | 15b4b9a | none |
| [operations.arguments-03](modules/operations.arguments.md) | Nothing tests `send_none`, `None` spread fields or a spread `encoder=` | low | fixed | none | f7ded6d | none |
| [operations.base-01](modules/operations.base.md) | A lower-case method on a declared operation is never cached or redirected | low | fixed | none | 3277d38 | none |
| [operations.base-02](modules/operations.base.md) | `errors=` on an operation is not checked | low | fixed | components.base-01 | bcfd5b6 | none |
| [operations.base-03](modules/operations.base.md) | A walk sends an iterator header with the first page only | low | fixed | none | 5720a78 | Partly: fixed for generators only. Other one-shot iterators, and walks whose next_page returns new options, still send an empty header from page 2; see Unproven U-50 to U-52. |
| [operations.base-04](modules/operations.base.md) | Nothing in `tests` checks `auth=` on an operation | low | fixed | none | 0f3d4f3 | none |
| [operations.base-05](modules/operations.base.md) | Nothing tests that two components at one path keep their own plan | low | fixed | none | 65984c3 | none |
| [operations.base-06](modules/operations.base.md) | A relative next link is resolved against the first page, not the page that gave it | low | fixed | none | c6c5c63 | none |
| [operations.blocking-01](modules/operations.blocking.md) | A bound call reports a signature that still has `self` | low | fixed | none | c4b9d1d | none |
| [operations.declarator-01](modules/operations.declarator.md) | Nothing checks the type of an `async def` declaration | low | fixed | none | cb7e80d | none |
| [operations.item_page-01](modules/operations.item_page.md) | Nothing type-checks a page whose items may be `None` | low | fixed | none | 82c8efc | none |
| [operations.paged_call-02](modules/operations.paged_call.md) | `.items()` is rejected for a page annotated `\| None` | low | fixed | operations.paged_call-01 | 34bd00c | none |
| [operations.paged_call-03](modules/operations.paged_call.md) | `pages` does not say a failing `next_page` raises `PaginationError` | low | fixed | none | fb9e649 | none |
| [operations.paged_call-04](modules/operations.paged_call.md) | The `.items()` overload for a plain list is not checked | low | fixed | none | 9988d7f | none |
| [operations.pages-01](modules/operations.pages.md) | A walk that follows a link drops `options.params`, and the guide says it keeps them | low | fixed | none | c678202 | none |
| [operations.pages-02](modules/operations.pages.md) | An `items` property that fails is reported as missing, and its error is lost | low | fixed | none | e36c2f3 | none |
| [operations.pages-03](modules/operations.pages.md) | Most rules for telling pages apart, and for what a link GET carries, are untested | low | fixed | none | 24f0261 | none |
| [operations.results-01](modules/operations.results.md) | Nothing tests that an empty body needs no media type | low | fixed | none | 6a0073b | none |
| [pagination.async_walk-01](modules/pagination.async_walk.md) | No test checks that an awaited page is fetched only when the loop reaches it | low | fixed | none | 60debc7 | none |
| [pagination.walk-01](modules/pagination.walk.md) | The docstring does not say that a link back to `first` fetches it again | low | fixed | none | be88314 | none |
| [pagination.walk-02](modules/pagination.walk.md) | No test follows a token of `0` | low | fixed | none | aae1d27 | none |
| [pagination.walk-03](modules/pagination.walk.md) | No test checks that a refused page is never requested | low | fixed | none | 541d707 | none |
| [params.base-01](modules/params.base.md) | A bare `Param` marker fails with an empty `NotImplementedError` | low | fixed | none | a4b03d6 | none |
| [params.base-02](modules/params.base.md) | `encoder` is documented as per item, but `Path` and `Header` pass it the whole value | low | fixed | none | 3d83d09 | none |
| [params.base-03](modules/params.base.md) | `Param.alias` docstring is false for `Header` | low | fixed | none | 1e7805f | none |
| [params.body-02](modules/params.body.md) | Docstring says multipart sends the value "as files" | low | fixed | none | 65dfdf8 | none |
| [params.header-01](modules/params.header.md) | No test checks every underscore is replaced, or that an alias is kept as written | low | fixed | none | 111dc33 | none |
| [params.location-01](modules/params.location.md) | No test checks the values of `Location` | low | fixed | none | aed0c1a | none |
| [params.query-01](modules/params.query.md) | Nothing tests what `send_none` does, or that `spread` drops `None` | low | stale | operations.arguments-03 | none | Already caught: send_none by test_an_empty_parameter_with_an_enum_name_is_named_by_its_value (added with engine.requests-02, ad5e428), spread by test_a_spread_argument_omits_none_fields_and_encodes_the_rest; all three mutations confirmed by a second agent |
| [ratelimit.reading-01](modules/ratelimit.reading.md) | A reading with no limit prints as `9/None requests remaining` | low | fixed | none | e2be8da | none |
| [ratelimit.reset-01](modules/ratelimit.reset.md) | A fraction of a second is cut off, so the wait ends too early | low | fixed | none | ec0bcd8 | none |
| [ratelimit.reset-02](modules/ratelimit.reset.md) | No test pins when it waits, or that the wait is never negative | low | fixed | none | 4dcf841 | none |
| [ratelimit.tracker-01](modules/ratelimit.tracker.md) | No test checks that a newer reading replaces the old one | low | fixed | none | b0642ab | none |
| [retry.budget-01](modules/retry.budget.md) | Ten successes do not earn back one retry | low | fixed | none | ef6926d | none |
| [retry.budget-02](modules/retry.budget.md) | Nothing checks that a capacity or refill of zero is accepted | low | fixed | none | 9fe0ae1 | none |
| [retry.budget-03](modules/retry.budget.md) | Nothing checks that threads sharing a budget cannot overspend it | low | fixed | none | bb2d402 | none |
| [retry.policy-01](modules/retry.policy.md) | `should_retry` returning False does not stop a rate limit read from another status | low | fixed | none | 1e8bb7c | none |
| [retry.policy-02](modules/retry.policy.md) | `statuses` is missing from the class docstring | low | fixed | none | 6d64050 | none |
| [retry.policy-03](modules/retry.policy.md) | Nothing checks that the wait is random below the bound | low | fixed | none | 6619996 | none |
| [testing.inventory-01](modules/testing.inventory.md) | Nothing checks the listed method, or that an OperationInfo goes in a set | low | fixed | none | 14ba85d | none |
| [testing.manifest-01](modules/testing.manifest.md) | A manifest's declared content type is ignored | low | fixed | none | 068eff1 | none |
| [testing.route-01](modules/testing.route.md) | Nothing checks that a route's own content type wins | low | fixed | none | acda11b | none |
| [testing.router-02](modules/testing.router.md) | Recorded headers are case-sensitive, so a "not sent" assertion passes wrongly | low | fixed | none | a0c4d6f | none |
| [testing.router-03](modules/testing.router.md) | A route that names a host hides the scripted answer | low | fixed | none | 158334f | none |
| [testing.router-04](modules/testing.router.md) | A fallback's response carries no request | low | fixed | none | a4fb41b | none |
| [testing.router-05](modules/testing.router.md) | Nothing checks blank query values, query order, host case, method case or the hidden password | low | fixed | none | 2837d3c | none |
| [testing.transport-01](modules/testing.transport.md) | A closed mock stream can still be read | low | fixed | messages.stream-01, messages.async_stream-01 | 25850e6 | none |
| [testing.transport-02](modules/testing.transport.md) | Nothing checks that a mock stream's head has no body | low | fixed | none | ba0e44e | none |
| [transports.async_httpx-01](modules/transports.async_httpx.md) | No test shows that the async transport installs the log filter | low | fixed | none | 9a25919 | none |
| [transports.checks-01](modules/transports.checks.md) | A transport class passed instead of an instance is accepted | low | fixed | none | a15462a | none |
| [transports.httpx-01](modules/transports.httpx.md) | No test checks that a streamed call's query stays out of the log | low | stale | none | none | Already caught by examples/httpbin test_no_logger_shows_a_query_or_a_password[sync-stream] and [async-stream]; mutation confirmed by a second agent |
| [transports.httpx_messages-02](modules/transports.httpx_messages.md) | A wrong `Content-Length` header lets a raw `h11` error escape | low | fixed | none | 819f29e | none |
| [transports.httpx_messages-03](modules/transports.httpx_messages.md) | The refusal of a bad URL can quote part of its password | low | fixed | messages.origins-01 | f4b3813 | none |
| [transports.httpx_messages-04](modules/transports.httpx_messages.md) | A transport that made and closed its own client says to lend it an open one | low | fixed | none | 1337539 | none |
| [transports.httpx_messages-05](modules/transports.httpx_messages.md) | No test covers a response header that arrives twice | low | fixed | none | d3586d4 | none |
| [transports.httpx_messages-06](modules/transports.httpx_messages.md) | No test reads the headers of a stream | low | fixed | none | 901de32 | none |
| [transports.log_filter-01](modules/transports.log_filter.md) | No test checks that the filter is added once | low | fixed | none | b12cd25 | none |
| [transports.sent_cookies-02](modules/transports.sent_cookies.md) | A server can remove a cookie the caller gave | low | fixed | none | b5ec1c9 | none |
| [twin-01](modules/twin.md) | Strings, parameters and fields ending `_async` are silently renamed | low | fixed | none | e5e3532 | none |
| [twin-02](modules/twin.md) | Awaited-only library names pass through and the twin fails when run | low | fixed | none | 5c341f1 | none |
| [twin-03](modules/twin.md) | `asyncio` under another name is not refused | low | fixed | none | 21ae093 | none |
| [twin-04](modules/twin.md) | `typing.Awaitable[int]` becomes `typing.int` | low | fixed | none | 22e7cd6 | none |
| [twin-05](modules/twin.md) | A source with a byte order mark is refused as invalid Python | low | fixed | none | 18ef1e3 | none |
| [twin-06](modules/twin.md) | Several rewrite and file guarantees have no test | low | fixed | none | 7aeda45 | none |
| [messages.query-05](modules/messages.query.md) | The bytes check in `query_scalar` can never decide anything | low | rejected | none | none | Not worth changing: not worth fixing: the explicit bytes check states the documented refusal (`bytes, or iterable and not text`) instead of leaving it to the fact that bytes types define `__iter__`; `is_collection` names them the same way, and removing it changes nothing a caller sees |

## Minor

True, but not worth fixing. None were recorded in this run.

## Unproven

Moved to [remaining.md](remaining.md), which holds everything still open: the U-
entries, the blocked finding, open decisions and unsettled doubts.

## Baseline

Every command runs against a copy. `COPY` stands for that copy's root.

| Check | Command | Result |
|---|---|---|
| Environment | `py -3.12 -m venv ENV`, then `ENV/Scripts/python -m pip install httpx2==2.18.1 pydantic==2.14.4 msgspec==0.23.0 pytest hypothesis ruff mypy pyright`. Again with `py -3.14`. Do not install `endpoint` itself: an editable install tests the wrong copy | Python 3.12 and 3.14. The workspace `.venv` cannot run the suite |
| Tests, Python 3.14 | `cd COPY/endpoint`, then `python -m pytest -q` | 2036 passed, 1 skipped |
| Tests, Python 3.12 | The same | 2034 passed, 3 skipped |
| Lint | `cd COPY/endpoint`, then `python -m ruff check src tests examples scripts` | clean |
| Types | `cd COPY/endpoint`, then `python -m mypy` | clean, 232 files |
| Types | `cd COPY/endpoint`, then `python -m pyright` | 0 errors, 0 warnings |
| Docstrings | `python -I .agents/skills/python-coding/scripts/lint_docs.py COPY/endpoint/src` | Compare with the result before the first fix |

## Areas

| Area | Depth | Files |
|---|---|---|
| adapters | deep | `endpoint/src/endpoint/adapters` |
| auth | deep | `endpoint/src/endpoint/auth` |
| binding | standard | `endpoint/src/endpoint/binding` |
| cache | deep | `endpoint/src/endpoint/cache` |
| clients | deep | `endpoint/src/endpoint/clients` |
| codecs | standard | `endpoint/src/endpoint/codecs` |
| components | standard | `endpoint/src/endpoint/components` |
| engine | deep | `endpoint/src/endpoint/engine` |
| errors | standard | `endpoint/src/endpoint/errors` |
| messages | deep | `endpoint/src/endpoint/messages` |
| mounts | standard | `endpoint/src/endpoint/mounts` |
| operations | standard | `endpoint/src/endpoint/operations` |
| pagination | standard | `endpoint/src/endpoint/pagination` |
| params | standard | `endpoint/src/endpoint/params` |
| ratelimit | standard | `endpoint/src/endpoint/ratelimit` |
| retry | standard | `endpoint/src/endpoint/retry` |
| testing | standard | `endpoint/src/endpoint/testing` |
| transports | deep | `endpoint/src/endpoint/transports` |
| twin | standard | `endpoint/src/endpoint/twin.py` |
| skipped | none | `endpoint/src/endpoint/__init__.py`, `endpoint/src/endpoint/adapters/__init__.py`, `endpoint/src/endpoint/auth/__init__.py`, `endpoint/src/endpoint/binding/__init__.py`, `endpoint/src/endpoint/cache/__init__.py`, `endpoint/src/endpoint/clients/__init__.py`, `endpoint/src/endpoint/codecs/__init__.py`, `endpoint/src/endpoint/components/__init__.py`, `endpoint/src/endpoint/engine/__init__.py`, `endpoint/src/endpoint/errors/__init__.py`, `endpoint/src/endpoint/messages/__init__.py`, `endpoint/src/endpoint/mounts/__init__.py`, `endpoint/src/endpoint/operations/__init__.py`, `endpoint/src/endpoint/pagination/__init__.py`, `endpoint/src/endpoint/params/__init__.py`, `endpoint/src/endpoint/ratelimit/__init__.py`, `endpoint/src/endpoint/retry/__init__.py`, `endpoint/src/endpoint/testing/__init__.py`, `endpoint/src/endpoint/transports/__init__.py`, `endpoint/src/endpoint/py.typed` |
