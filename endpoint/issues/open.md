# Open issues

Generated from reports. Closed issues: [closed.md](closed.md).

| Status | Count |
|---|---:|
| unverified | 40 |
| open | 43 |
| blocked | 2 |
| deferred | 1 |
| Total | 86 |

| Type | Serious | High | Medium | Low | Total |
|---|---:|---:|---:|---:|---:|
| bug | 0 | 0 | 1 | 51 | 52 |
| contract | 0 | 0 | 0 | 21 | 21 |
| security | 1 | 0 | 0 | 1 | 2 |
| concurrency | 0 | 0 | 0 | 0 | 0 |
| resource | 0 | 0 | 0 | 0 | 0 |
| performance | 0 | 0 | 0 | 2 | 2 |
| compatibility | 0 | 0 | 0 | 0 | 0 |
| typing | 0 | 0 | 0 | 1 | 1 |
| test | 0 | 0 | 0 | 3 | 3 |
| docs | 0 | 0 | 0 | 5 | 5 |
| simplicity | 0 | 0 | 0 | 0 | 0 |
| boundary | 0 | 0 | 0 | 0 | 0 |
| naming | 0 | 0 | 0 | 0 | 0 |
| other | 0 | 0 | 0 | 0 | 0 |

## Unverified

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [BUG-0122](reports/BUG-0122.md) | With `PydanticAdapter`, a null or odd value in an enum, validator or dataclass can let a raw Python error out | bug | medium | Check historical fix. |
| [BUG-0025](reports/BUG-0025.md) | A default that names an earlier parameter is not filled | bug | low | Check historical fix. |
| [BUG-0027](reports/BUG-0027.md) | AdapterRegistry sends a Pydantic dataclass to StdlibAdapter, which silently drops aliased values | bug | low | Check historical fix. |
| [BUG-0030](reports/BUG-0030.md) | A type msgspec cannot build raises a raw `TypeError` or `NameError` after the request | bug | low | Check historical fix. |
| [BUG-0035](reports/BUG-0035.md) | A Pydantic dataclass is sent without its aliases | bug | low | Check historical fix. |
| [BUG-0061](reports/BUG-0061.md) | `check_host` accepts a bad port and stray spaces | bug | low | Check historical fix. |
| [BUG-0068](reports/BUG-0068.md) | A component's `HOST` is not checked | bug | low | Check historical fix. |
| [BUG-0094](reports/BUG-0094.md) | `decode_text` lets a raw `UnicodeError` or `ValueError` escape | bug | low | Check historical fix. |
| [BUG-0098](reports/BUG-0098.md) | Spreading `bytes` lets a raw `JSONDecodeError` escape | bug | low | Check historical fix. |
| [BUG-0101](reports/BUG-0101.md) | A walk sends an iterator header with the first page only | bug | low | Check historical fix. Partly: fixed for generators only. Other one-shot iterators, and walks whose n |
| [BUG-0102](reports/BUG-0102.md) | A relative next link is resolved against the first page, not the page that gave it | bug | low | Check historical fix. |
| [BUG-0109](reports/BUG-0109.md) | A manifest's declared content type is ignored | bug | low | Check historical fix. |
| [BUG-0110](reports/BUG-0110.md) | Recorded headers are case-sensitive, so a "not sent" assertion passes wrongly | bug | low | Check historical fix. |
| [BUG-0113](reports/BUG-0113.md) | A transport class passed instead of an instance is accepted | bug | low | Check historical fix. |
| [BUG-0117](reports/BUG-0117.md) | Strings, parameters and fields ending `_async` are silently renamed | bug | low | Check historical fix. |
| [BUG-0161](reports/BUG-0161.md) | A transport class with a decorated `send` is accepted, and the first call fails with a raw `TypeError` | bug | low | Check historical fix. |
| [BUG-0169](reports/BUG-0169.md) | A module's own `next` or `iter` captures the call the converter writes for `anext` or `aiter` | bug | low |  |
| [BUG-0172](reports/BUG-0172.md) | A variadic type parameter default stays unresolved | bug | low | Check historical proof and scope. |
| [BUG-0173](reports/BUG-0173.md) | Struct and string subclass fail together | bug | low | Check historical proof and scope. |
| [BUG-0174](reports/BUG-0174.md) | Unhashable set member raises DefinitionError on old msgspec | bug | low | Check historical proof and scope. |
| [BUG-0175](reports/BUG-0175.md) | Non-finite Any fields become null | bug | low | Check historical proof and scope. |
| [BUG-0176](reports/BUG-0176.md) | One-shot Collection parameters disappear | bug | low | Check historical proof and scope. |
| [BUG-0177](reports/BUG-0177.md) | Deep Pydantic enum input raises RecursionError | bug | low | Check historical proof and scope. |
| [BUG-0178](reports/BUG-0178.md) | A lone surrogate appears in an XML error | bug | low | Check historical proof and scope. |
| [BUG-0179](reports/BUG-0179.md) | A deeply nested dotted Awaitable survives conversion | bug | low | Check historical proof and scope. |
| [BUG-0180](reports/BUG-0180.md) | Misleading blank CSV header diagnostic | bug | low | Check historical proof and scope. |
| [BUG-0181](reports/BUG-0181.md) | A bodiless 303 redirect retains encoding and language | bug | low | Check historical proof and scope. |
| [BUG-0182](reports/BUG-0182.md) | Assigning the exported chunk size has no effect | bug | low | Owner intent unknown. No recommendation recorded. |
| [CONTRACT-0014](reports/CONTRACT-0014.md) | An adapter with no `convert()` raises the wrong error class in the registry | contract | low | Check historical fix. |
| [CONTRACT-0016](reports/CONTRACT-0016.md) | Construction errors are not documented | contract | low | Check historical fix. |
| [CONTRACT-0018](reports/CONTRACT-0018.md) | A `TransportError` from `refresh` is retried and need not reach the caller | contract | low | Check historical fix. |
| [CONTRACT-0036](reports/CONTRACT-0036.md) | `idempotency_key` docstring says `None` always generates a key | contract | low | Check historical fix. |
| [CONTRACT-0046](reports/CONTRACT-0046.md) | The module docstring says a template is parsed only once | contract | low | Check historical fix. |
| [CONTRACT-0052](reports/CONTRACT-0052.md) | The docstring does not say that a link back to `first` fetches it again | contract | low | Check historical fix. |
| [CONTRACT-0075](reports/CONTRACT-0075.md) | A number of over 4,300 digits in a query, path or form raises a raw `ValueError` | contract | low | Check historical fix. |
| [PERFORMANCE-0002](reports/PERFORMANCE-0002.md) | Every object fills every field's type, even for a class with no parameters | performance | low | Check historical fix. |
| [PERFORMANCE-0006](reports/PERFORMANCE-0006.md) | A hostile `Link` header makes `links` take seconds | performance | low | Check historical fix. Fixed by messages.response-01; still add its test |
| [TEST-0019](reports/TEST-0019.md) | No test checks that a text body is quoted, or that a validation error keeps its cause | test | low | Check historical fix. |
| [TEST-0112](reports/TEST-0112.md) | Registry fallback guard lacks a regression test | test | low | Check historical proof and scope. |
| [TYPING-0001](reports/TYPING-0001.md) | Asking Python for the parameters of `.pages` or `.items` shows only `*args, **kwargs` | typing | low | Check historical fix. Legitimate: the reported signature is wrong and reading the hints raises. The |

## Open

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [SECURITY-0008](reports/SECURITY-0008.md) | HTTPX's request log shows a URL's fragment, and a token or password in it | security | serious | Three docstrings in the file name only the query and user information; correct them too, as **Fix** |
| [BUG-0134](reports/BUG-0134.md) | Sending a Pydantic model whose own code fails, or that could not be built, raises a raw error | bug | low | Wider than first reported: a computed field on an ordinary, valid model fails the same way. Catch `N |
| [BUG-0135](reports/BUG-0135.md) | A Pydantic dataclass inside a standard dataclass silently loses its aliased values | bug | low |  |
| [BUG-0136](reports/BUG-0136.md) | `StdlibAdapter` accepts items for a type that says the list is empty | bug | low | Legitimate: the result breaks the declared type, and the other two adapters refuse it. |
| [BUG-0137](reports/BUG-0137.md) | `StdlibAdapter` refuses every valid `Flag` value, and accepts a list in its place | bug | low | The fix is a branch of its own before the `Mapping` one, not a longer exclusion on the `Collection` |
| [BUG-0139](reports/BUG-0139.md) | A `type` alias declared in a generic class gives plain dictionaries instead of models | bug | low |  |
| [BUG-0140](reports/BUG-0140.md) | With an operation named `list`, a class or alias in the component's body is replaced by the module's, or refused | bug | low |  |
| [BUG-0141](reports/BUG-0141.md) | A decorated operation silently uses a class from the decorator's module | bug | low |  |
| [BUG-0142](reports/BUG-0142.md) | Under `from __future__ import annotations`, an encoder defined in the class body is silently replaced by a builtin or module function of the same name | bug | low |  |
| [BUG-0143](reports/BUG-0143.md) | Calling the form codec yourself writes an enum key as `Op.GTE` | bug | low | Legitimate: FormCodec is public, and the same key is written two ways depending on its depth. |
| [BUG-0144](reports/BUG-0144.md) | A component's `HOST` that a client would refuse is accepted, and fails only when called | bug | low |  |
| [BUG-0145](reports/BUG-0145.md) | A form or job sent with its own `Content-Length` fails when the API answers with a 303 | bug | low |  |
| [BUG-0146](reports/BUG-0146.md) | A malformed redirect address from the server raises a bare `ValueError` | bug | low | The change is in `transports.httpx_messages`, not `engine.hops`; its findings -01, -02 and -03 chang |
| [BUG-0147](reports/BUG-0147.md) | A `Host` header you set is sent on to a different server after a redirect | bug | low |  |
| [BUG-0148](reports/BUG-0148.md) | A redirected GET that uploads from an object that can be read only once sends an empty file the second time | bug | low | Legitimate: data is lost and the call reports success. Failing with the redirect's status is the hon |
| [BUG-0151](reports/BUG-0151.md) | A very long time limit fails with a raw OverflowError | bug | low |  |
| [BUG-0157](reports/BUG-0157.md) | The mock accepts a wrong `Content-Length` on a file upload, which the real transport refuses | bug | low |  |
| [BUG-0158](reports/BUG-0158.md) | The mock accepts a header named twice in different case that the real transport refuses | bug | low |  |
| [BUG-0163](reports/BUG-0163.md) | Over HTTP/2 a broken response raises a raw `h2` error or blames the request | bug | low |  |
| [BUG-0164](reports/BUG-0164.md) | A `Transfer-Encoding` that can never be sent is retried, and the mock accepts it | bug | low |  |
| [BUG-0165](reports/BUG-0165.md) | The twin is written although it cannot work, when an `asyncio` submodule is imported or `aclosing` is reached through an alias | bug | low |  |
| [BUG-0166](reports/BUG-0166.md) | Your own function or parameter named `aiter` or `anext` is silently swapped for the builtin, sometimes giving wrong results | bug | low |  |
| [BUG-0167](reports/BUG-0167.md) | The converter changes `bytes`, and `async with` or `async for` in a string, without warning | bug | low | The line of `SUFFIXED` needs wrapping under 88 columns. The guide's sentence is twin-04's. |
| [BUG-0168](reports/BUG-0168.md) | The converter leaves `builtins.anext(...)` in the blocking copy, which then fails when it runs | bug | low | Legitimate: write_twin promises to refuse what still awaits, and writes a broken copy. The report co |
| [CONTRACT-0063](reports/CONTRACT-0063.md) | `MsgspecAdapter` reports some types it cannot build as a raw error or a bad response | contract | low | Check the type only after a failure. Building it first, as first proposed, let a raw `RecursionError |
| [CONTRACT-0065](reports/CONTRACT-0065.md) | `StdlibAdapter` lets a raw error out for a number of over 4,300 digits or a signalling NaN | contract | low |  |
| [CONTRACT-0066](reports/CONTRACT-0066.md) | `StdlibAdapter` returns a plain `dict` for `Counter`, `OrderedDict` and `defaultdict`, and leaves a `Counter`'s keys as text | contract | low | Legitimate: the result is not the declared class, and a Counter's keys have the wrong type with no e |
| [CONTRACT-0068](reports/CONTRACT-0068.md) | `type_argument` returns `Ts` itself instead of raising when nothing filled it | contract | low |  |
| [CONTRACT-0069](reports/CONTRACT-0069.md) | A generic class whose default is another of its own parameters is not understood | contract | low | Legitimate: a default naming an earlier parameter is valid typing, and Endpoint refuses it. |
| [CONTRACT-0070](reports/CONTRACT-0070.md) | Declaring an operation from a `functools.partial` fails with an unclear `AttributeError` | contract | low | Legitimate: a wrong declaration should raise Endpoint's own error and say what is needed. |
| [CONTRACT-0071](reports/CONTRACT-0071.md) | A client refuses a `Fraction` or `Decimal` time limit that a single call accepts | contract | low |  |
| [CONTRACT-0072](reports/CONTRACT-0072.md) | A redirect to an address that is not valid is reported as a mistake in the caller's request | contract | low |  |
| [CONTRACT-0073](reports/CONTRACT-0073.md) | A QUERY call is not retried, though its standard says it is safe to repeat | contract | low |  |
| [CONTRACT-0074](reports/CONTRACT-0074.md) | A time limit that is an enormous number or a deeply nested list fails with a raw Python error | contract | low | Keep `timeout=10**400` working: the test of messages.options-02 asks for it. |
| [CONTRACT-0076](reports/CONTRACT-0076.md) | A mount that fixes a value to `None` over one already set raises the wrong kind of error | contract | low |  |
| [CONTRACT-0079](reports/CONTRACT-0079.md) | A `Decimal` or `Fraction` timeout works for one call but crashes when given to the transport | contract | low |  |
| [DOCS-0002](reports/DOCS-0002.md) | `url_for` does not say that it raises for a malformed path or a closed client | docs | low |  |
| [DOCS-0005](reports/DOCS-0005.md) | The reliability guide does not say a "no" can be overridden for rate limits | docs | low |  |
| [DOCS-0006](reports/DOCS-0006.md) | The guide does not tell transport authors to keep `is_foreign`, so a wrapper can send cookies to other hosts | docs | low |  |
| [DOCS-0007](reports/DOCS-0007.md) | Over HTTP/2, a wrong `Content-Length` gives a different error than documented | docs | low |  |
| [DOCS-0008](reports/DOCS-0008.md) | The guide does not say the converter refuses strings, parameters and fields it would rename | docs | low |  |
| [SECURITY-0011](reports/SECURITY-0011.md) | A value filled into the port of an address can send the request to another host | security | low | Legitimate: a value meant for a port can choose the host that receives the request. |
| [TEST-0111](reports/TEST-0111.md) | No test guards the message for a line break in a header that mentions `Content-Length` | test | low | Keep the condition when fixing transports.httpx_messages-02 and -03, which change the same function. |

## Blocked

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [CONTRACT-0009](reports/CONTRACT-0009.md) | A class's own parameter defaults are ignored | contract | low | Failed twice and was reverted. Structs, slots and frozen dataclasses, and dataclasses decoded by Pyd |
| [CONTRACT-0064](reports/CONTRACT-0064.md) | With `PydanticAdapter`, a type that cannot be built can let a raw Python error out | contract | low | Failed its check twice; not merged (09a7cc9 and d1083c5 on endpoint-002/adapters.structure-01). Firs |

## Deferred

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [BUG-0170](reports/BUG-0170.md) | A relative next link that points at itself is followed for 1,000 requests | bug | low | Legacy declined. Not a bug. RFC 3986 resolves the link this way, each address is new, and the guide' |
