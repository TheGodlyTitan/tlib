# Issues

Generated from reports. Open severity counts.

| Status | Count |
|---|---:|
| unverified | 40 |
| open | 43 |
| blocked | 2 |
| deferred | 1 |
| fixed | 312 |
| stale | 8 |
| duplicate | 0 |
| rejected | 3 |
| Total | 409 |

| Type | Serious | High | Medium | Low | Total |
|---|---:|---:|---:|---:|---:|
| bug | 0 | 0 | 0 | 23 | 182 |
| contract | 0 | 0 | 0 | 12 | 80 |
| security | 1 | 0 | 0 | 1 | 11 |
| concurrency | 0 | 0 | 0 | 0 | 1 |
| resource | 0 | 0 | 0 | 0 | 0 |
| performance | 0 | 0 | 0 | 0 | 6 |
| compatibility | 0 | 0 | 0 | 0 | 2 |
| typing | 0 | 0 | 0 | 0 | 1 |
| test | 0 | 0 | 0 | 1 | 114 |
| docs | 0 | 0 | 0 | 5 | 8 |
| simplicity | 0 | 0 | 0 | 0 | 3 |
| boundary | 0 | 0 | 0 | 0 | 0 |
| naming | 0 | 0 | 0 | 0 | 0 |
| other | 0 | 0 | 0 | 0 | 1 |

## Unverified

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [BUG-0122](reports/BUG-0122.md) | With `PydanticAdapter`, a null or odd value in an enum, validator or dataclass can let a raw Python error out | bug | medium | Check historical fix.  |
| [BUG-0025](reports/BUG-0025.md) | A default that names an earlier parameter is not filled | bug | low | Check historical fix.  |
| [BUG-0027](reports/BUG-0027.md) | AdapterRegistry sends a Pydantic dataclass to StdlibAdapter, which silently drops aliased values | bug | low | Check historical fix.  |
| [BUG-0030](reports/BUG-0030.md) | A type msgspec cannot build raises a raw `TypeError` or `NameError` after the request | bug | low | Check historical fix.  |
| [BUG-0035](reports/BUG-0035.md) | A Pydantic dataclass is sent without its aliases | bug | low | Check historical fix.  |
| [BUG-0061](reports/BUG-0061.md) | `check_host` accepts a bad port and stray spaces | bug | low | Check historical fix.  |
| [BUG-0068](reports/BUG-0068.md) | A component's `HOST` is not checked | bug | low | Check historical fix.  |
| [BUG-0094](reports/BUG-0094.md) | `decode_text` lets a raw `UnicodeError` or `ValueError` escape | bug | low | Check historical fix.  |
| [BUG-0098](reports/BUG-0098.md) | Spreading `bytes` lets a raw `JSONDecodeError` escape | bug | low | Check historical fix.  |
| [BUG-0101](reports/BUG-0101.md) | A walk sends an iterator header with the first page only | bug | low | Check historical fix. Partly: fixed for generators only. Other one-shot iterators, and walks whose n |
| [BUG-0102](reports/BUG-0102.md) | A relative next link is resolved against the first page, not the page that gave it | bug | low | Check historical fix.  |
| [BUG-0109](reports/BUG-0109.md) | A manifest's declared content type is ignored | bug | low | Check historical fix.  |
| [BUG-0110](reports/BUG-0110.md) | Recorded headers are case-sensitive, so a "not sent" assertion passes wrongly | bug | low | Check historical fix.  |
| [BUG-0113](reports/BUG-0113.md) | A transport class passed instead of an instance is accepted | bug | low | Check historical fix.  |
| [BUG-0117](reports/BUG-0117.md) | Strings, parameters and fields ending `_async` are silently renamed | bug | low | Check historical fix.  |
| [BUG-0161](reports/BUG-0161.md) | A transport class with a decorated `send` is accepted, and the first call fails with a raw `TypeError` | bug | low | Check historical fix.  |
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
| [CONTRACT-0014](reports/CONTRACT-0014.md) | An adapter with no `convert()` raises the wrong error class in the registry | contract | low | Check historical fix.  |
| [CONTRACT-0016](reports/CONTRACT-0016.md) | Construction errors are not documented | contract | low | Check historical fix.  |
| [CONTRACT-0018](reports/CONTRACT-0018.md) | A `TransportError` from `refresh` is retried and need not reach the caller | contract | low | Check historical fix.  |
| [CONTRACT-0036](reports/CONTRACT-0036.md) | `idempotency_key` docstring says `None` always generates a key | contract | low | Check historical fix.  |
| [CONTRACT-0046](reports/CONTRACT-0046.md) | The module docstring says a template is parsed only once | contract | low | Check historical fix.  |
| [CONTRACT-0052](reports/CONTRACT-0052.md) | The docstring does not say that a link back to `first` fetches it again | contract | low | Check historical fix.  |
| [CONTRACT-0075](reports/CONTRACT-0075.md) | A number of over 4,300 digits in a query, path or form raises a raw `ValueError` | contract | low | Check historical fix.  |
| [PERFORMANCE-0002](reports/PERFORMANCE-0002.md) | Every object fills every field's type, even for a class with no parameters | performance | low | Check historical fix.  |
| [PERFORMANCE-0006](reports/PERFORMANCE-0006.md) | A hostile `Link` header makes `links` take seconds | performance | low | Check historical fix. Fixed by messages.response-01; still add its test |
| [TEST-0019](reports/TEST-0019.md) | No test checks that a text body is quoted, or that a validation error keeps its cause | test | low | Check historical fix.  |
| [TEST-0112](reports/TEST-0112.md) | Registry fallback guard lacks a regression test | test | low | Check historical proof and scope. |
| [TYPING-0001](reports/TYPING-0001.md) | Asking Python for the parameters of `.pages` or `.items` shows only `*args, **kwargs` | typing | low | Check historical fix. Legitimate: the reported signature is wrong and reading the hints raises. The  |

## Open

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [SECURITY-0008](reports/SECURITY-0008.md) | HTTPX's request log shows a URL's fragment, and a token or password in it | security | serious | Three docstrings in the file name only the query and user information; correct them too, as **Fix**  |
| [BUG-0134](reports/BUG-0134.md) | Sending a Pydantic model whose own code fails, or that could not be built, raises a raw error | bug | low | Wider than first reported: a computed field on an ordinary, valid model fails the same way. Catch `N |
| [BUG-0135](reports/BUG-0135.md) | A Pydantic dataclass inside a standard dataclass silently loses its aliased values | bug | low |  |
| [BUG-0136](reports/BUG-0136.md) | `StdlibAdapter` accepts items for a type that says the list is empty | bug | low | Legitimate: the result breaks the declared type, and the other two adapters refuse it.  |
| [BUG-0137](reports/BUG-0137.md) | `StdlibAdapter` refuses every valid `Flag` value, and accepts a list in its place | bug | low | The fix is a branch of its own before the `Mapping` one, not a longer exclusion on the `Collection`  |
| [BUG-0139](reports/BUG-0139.md) | A `type` alias declared in a generic class gives plain dictionaries instead of models | bug | low |  |
| [BUG-0140](reports/BUG-0140.md) | With an operation named `list`, a class or alias in the component's body is replaced by the module's, or refused | bug | low |  |
| [BUG-0141](reports/BUG-0141.md) | A decorated operation silently uses a class from the decorator's module | bug | low |  |
| [BUG-0142](reports/BUG-0142.md) | Under `from __future__ import annotations`, an encoder defined in the class body is silently replaced by a builtin or module function of the same name | bug | low |  |
| [BUG-0143](reports/BUG-0143.md) | Calling the form codec yourself writes an enum key as `Op.GTE` | bug | low | Legitimate: FormCodec is public, and the same key is written two ways depending on its depth.  |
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
| [BUG-0167](reports/BUG-0167.md) | The converter changes `bytes`, and `async with` or `async for` in a string, without warning | bug | low | The line of `SUFFIXED` needs wrapping under 88 columns. The guide's sentence is twin-04's.  |
| [BUG-0168](reports/BUG-0168.md) | The converter leaves `builtins.anext(...)` in the blocking copy, which then fails when it runs | bug | low | Legitimate: write_twin promises to refuse what still awaits, and writes a broken copy. The report co |
| [CONTRACT-0063](reports/CONTRACT-0063.md) | `MsgspecAdapter` reports some types it cannot build as a raw error or a bad response | contract | low | Check the type only after a failure. Building it first, as first proposed, let a raw `RecursionError |
| [CONTRACT-0065](reports/CONTRACT-0065.md) | `StdlibAdapter` lets a raw error out for a number of over 4,300 digits or a signalling NaN | contract | low |  |
| [CONTRACT-0066](reports/CONTRACT-0066.md) | `StdlibAdapter` returns a plain `dict` for `Counter`, `OrderedDict` and `defaultdict`, and leaves a `Counter`'s keys as text | contract | low | Legitimate: the result is not the declared class, and a Counter's keys have the wrong type with no e |
| [CONTRACT-0068](reports/CONTRACT-0068.md) | `type_argument` returns `Ts` itself instead of raising when nothing filled it | contract | low |  |
| [CONTRACT-0069](reports/CONTRACT-0069.md) | A generic class whose default is another of its own parameters is not understood | contract | low | Legitimate: a default naming an earlier parameter is valid typing, and Endpoint refuses it.  |
| [CONTRACT-0070](reports/CONTRACT-0070.md) | Declaring an operation from a `functools.partial` fails with an unclear `AttributeError` | contract | low | Legitimate: a wrong declaration should raise Endpoint's own error and say what is needed.  |
| [CONTRACT-0071](reports/CONTRACT-0071.md) | A client refuses a `Fraction` or `Decimal` time limit that a single call accepts | contract | low |  |
| [CONTRACT-0072](reports/CONTRACT-0072.md) | A redirect to an address that is not valid is reported as a mistake in the caller's request | contract | low |  |
| [CONTRACT-0073](reports/CONTRACT-0073.md) | A QUERY call is not retried, though its standard says it is safe to repeat | contract | low |  |
| [CONTRACT-0074](reports/CONTRACT-0074.md) | A time limit that is an enormous number or a deeply nested list fails with a raw Python error | contract | low | Keep `timeout=10**400` working: the test of messages.options-02 asks for it.  |
| [CONTRACT-0076](reports/CONTRACT-0076.md) | A mount that fixes a value to `None` over one already set raises the wrong kind of error | contract | low |  |
| [CONTRACT-0079](reports/CONTRACT-0079.md) | A `Decimal` or `Fraction` timeout works for one call but crashes when given to the transport | contract | low |  |
| [DOCS-0002](reports/DOCS-0002.md) | `url_for` does not say that it raises for a malformed path or a closed client | docs | low |  |
| [DOCS-0005](reports/DOCS-0005.md) | The reliability guide does not say a "no" can be overridden for rate limits | docs | low |  |
| [DOCS-0006](reports/DOCS-0006.md) | The guide does not tell transport authors to keep `is_foreign`, so a wrapper can send cookies to other hosts | docs | low |  |
| [DOCS-0007](reports/DOCS-0007.md) | Over HTTP/2, a wrong `Content-Length` gives a different error than documented | docs | low |  |
| [DOCS-0008](reports/DOCS-0008.md) | The guide does not say the converter refuses strings, parameters and fields it would rename | docs | low |  |
| [SECURITY-0011](reports/SECURITY-0011.md) | A value filled into the port of an address can send the request to another host | security | low | Legitimate: a value meant for a port can choose the host that receives the request.  |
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

## Fixed

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [SECURITY-0001](reports/SECURITY-0001.md) | Two users whose credentials are set on the HTTPX client can be given each other's cached pages | security | serious | The change is in `transports.httpx_messages`; the documented limit is in `engine.exchange` |
| [SECURITY-0002](reports/SECURITY-0002.md) | With an auth that picks between several keys, one user's page can be cached as another's | security | serious | Answer (a) goes against learning l-048d512e, which kept this branch to save a request; replace the l |
| [SECURITY-0003](reports/SECURITY-0003.md) | A host whose password has an unencoded slash is accepted, and the password is printed | security | serious | messages.origins-02 changes one case of test_an_at_sign_after_the_host_hides_no_more, which this rep |
| [SECURITY-0004](reports/SECURITY-0004.md) | A password with an unencoded `/`, in a complete address given to a call, is printed in errors and logs | security | serious |  |
| [SECURITY-0005](reports/SECURITY-0005.md) | A path value that a server reads as `..` can reach another resource | security | serious |  |
| [SECURITY-0006](reports/SECURITY-0006.md) | Credentials set on Endpoint's own HTTPX transport are sent to other hosts | security | serious | The change is in `transports.httpx_messages`, called from both transports |
| [SECURITY-0007](reports/SECURITY-0007.md) | A cookie or token in a malformed response is shown in the error | security | serious |  |
| [BUG-0001](reports/BUG-0001.md) | A union does not look behind an alias, `NewType` or `Annotated` | bug | medium |  |
| [BUG-0002](reports/BUG-0002.md) | `repr` shows an API key that is used as the username | bug | medium |  |
| [BUG-0003](reports/BUG-0003.md) | `close()` while another thread uses the store crashes Python | bug | medium |  |
| [BUG-0004](reports/BUG-0004.md) | A coroutine function is accepted where nothing will await it | bug | medium |  |
| [BUG-0005](reports/BUG-0005.md) | A cell with no text form is sent as its Python `repr` | bug | medium |  |
| [BUG-0006](reports/BUG-0006.md) | A short row gives `None`, though every value is said to be text | bug | medium |  |
| [BUG-0007](reports/BUG-0007.md) | A list of models fails when the first one leaves out an optional field | bug | medium |  |
| [BUG-0008](reports/BUG-0008.md) | A client's `Content-Type` header replaces the body's own type, so uploads break | bug | medium |  |
| [BUG-0009](reports/BUG-0009.md) | The query of a relative path is read as part of the path | bug | medium |  |
| [BUG-0010](reports/BUG-0010.md) | A break out of the loop closes the stream, so the rest cannot be read | bug | medium |  |
| [BUG-0011](reports/BUG-0011.md) | `links` misreads valid `Link` headers, so a page walk can stop early or go to the wrong page | bug | medium |  |
| [BUG-0012](reports/BUG-0012.md) | A read after a break returns an empty body with no error | bug | medium |  |
| [BUG-0013](reports/BUG-0013.md) | A placeholder in a declared path's query lets a value add parameters | bug | medium |  |
| [BUG-0014](reports/BUG-0014.md) | Two mounts that differ only in fixed values count as one call | bug | medium |  |
| [BUG-0015](reports/BUG-0015.md) | The mock accepts requests the real transport cannot send | bug | medium |  |
| [BUG-0016](reports/BUG-0016.md) | A client's own `params` replace the whole query of every request | bug | medium |  |
| [BUG-0123](reports/BUG-0123.md) | An enum or list class that refuses a value lets a raw error out, and can break a valid response | bug | medium |  |
| [BUG-0124](reports/BUG-0124.md) | With a cache, answers of "not modified" never refill the retry budget, so after an outage retries can stay switched off | bug | medium |  |
| [BUG-0125](reports/BUG-0125.md) | Setting `Content-Type` on an upload makes the API receive no files | bug | medium |  |
| [BUG-0126](reports/BUG-0126.md) | An empty idempotency key makes a payment repeat with no protection | bug | medium |  |
| [BUG-0127](reports/BUG-0127.md) | After a redirect, a relative next link asks for the wrong address | bug | medium |  |
| [BUG-0128](reports/BUG-0128.md) | A walk can drop, or wrongly repeat, a header built from a one-shot iterator | bug | medium |  |
| [CONTRACT-0001](reports/CONTRACT-0001.md) | Mapping keys are never built | contract | medium |  |
| [CONTRACT-0002](reports/CONTRACT-0002.md) | The class docstring says Rails reads `parent[0]` as a list, and it does not | contract | medium |  |
| [CONTRACT-0003](reports/CONTRACT-0003.md) | A model's `bytes` field in a multipart body is not sent as a file | contract | medium |  |
| [CONTRACT-0004](reports/CONTRACT-0004.md) | Pyright on Python 3.13 and later rejects `.items()` on a `Result[Page]` listing | contract | medium |  |
| [CONTRACT-0005](reports/CONTRACT-0005.md) | `Body(FORM_MEDIA)` silently sends JSON | contract | medium |  |
| [CONTRACT-0006](reports/CONTRACT-0006.md) | Cookies given to a transport go to every host, links and redirects included | contract | medium |  |
| [CONTRACT-0060](reports/CONTRACT-0060.md) | Pages reached through a next link are sent without the client's query parameters | contract | medium |  |
| [PERFORMANCE-0001](reports/PERFORMANCE-0001.md) | Nested tagged unions take exponential time on valid data | performance | medium |  |
| [SECURITY-0009](reports/SECURITY-0009.md) | A long hostile link or redirect takes seconds to be refused | security | medium | Keep the lookahead's end, `[^/?#&=]*(?:[/?#]\|$)`, the same as the one after `[^@]*@`; if they differ |
| [SECURITY-0010](reports/SECURITY-0010.md) | A 230-byte answer from a server can freeze the whole program for seconds or hours | security | medium |  |
| [TEST-0001](reports/TEST-0001.md) | Nothing checks that a second expiry renews again | test | medium |  |
| [TEST-0002](reports/TEST-0002.md) | No test shows that another origin gets no default query or client credential | test | medium |  |
| [BUG-0017](reports/BUG-0017.md) | A NaN or infinite float is sent as invalid JSON | bug | low |  |
| [BUG-0018](reports/BUG-0018.md) | A very deeply nested request body raises a bare `RecursionError` | bug | low |  |
| [BUG-0019](reports/BUG-0019.md) | `open_alias` stops at a `NewType` | bug | low |  |
| [BUG-0020](reports/BUG-0020.md) | Some annotations that cannot be resolved escape raw, or pass unchecked | bug | low |  |
| [BUG-0021](reports/BUG-0021.md) | A `*Ts` parameter takes only its first argument | bug | low |  |
| [BUG-0022](reports/BUG-0022.md) | A type parameter's default is ignored unless the class is subclassed | bug | low |  |
| [BUG-0023](reports/BUG-0023.md) | A type argument written as text in a base class is never resolved | bug | low |  |
| [BUG-0024](reports/BUG-0024.md) | A parameter passed through a generic Pydantic subclass is lost | bug | low |  |
| [BUG-0026](reports/BUG-0026.md) | A variadic parameter shifts the arguments of those after it | bug | low |  |
| [BUG-0028](reports/BUG-0028.md) | AdapterRegistry.encode raises a bare RecursionError for a circular or deeply nested body | bug | low |  |
| [BUG-0029](reports/BUG-0029.md) | A body that is not UTF-8 raises a bare `UnicodeDecodeError` on msgspec below 0.23 | bug | low |  |
| [BUG-0031](reports/BUG-0031.md) | `convert` lets a `RecursionError` escape | bug | low |  |
| [BUG-0032](reports/BUG-0032.md) | A NaN or infinite float is sent as `null` | bug | low |  |
| [BUG-0033](reports/BUG-0033.md) | A body with a UTF-8 byte order mark is refused when a type is declared | bug | low |  |
| [BUG-0034](reports/BUG-0034.md) | A union is validated in the order another union was first seen in | bug | low |  |
| [BUG-0036](reports/BUG-0036.md) | Bad text inside a top-level `Json` is reported as a body that is not JSON | bug | low |  |
| [BUG-0037](reports/BUG-0037.md) | NaN and infinity are sent as invalid JSON | bug | low |  |
| [BUG-0038](reports/BUG-0038.md) | A very deeply nested request body raises a bare `RecursionError` | bug | low |  |
| [BUG-0039](reports/BUG-0039.md) | `PydanticAdapter` refuses a byte order mark when a type is declared | bug | low |  |
| [BUG-0040](reports/BUG-0040.md) | A NaN or infinite float is sent as invalid JSON | bug | low |  |
| [BUG-0041](reports/BUG-0041.md) | A very deeply nested request body raises a bare `RecursionError` | bug | low |  |
| [BUG-0042](reports/BUG-0042.md) | `NewType` and `Final` types are returned unbuilt | bug | low | Fixed by adapters.fields-01; still add its test |
| [BUG-0043](reports/BUG-0043.md) | Some containers are returned unbuilt or as the wrong type | bug | low |  |
| [BUG-0044](reports/BUG-0044.md) | Ordinary errors from `__post_init__` escape raw | bug | low |  |
| [BUG-0045](reports/BUG-0045.md) | A query key is sent beside a parameter of the same name | bug | low |  |
| [BUG-0046](reports/BUG-0046.md) | A credential that is not text is sent as something else | bug | low |  |
| [BUG-0047](reports/BUG-0047.md) | `type_argument` lets a raw `AttributeError` escape for a dotted name | bug | low |  |
| [BUG-0048](reports/BUG-0048.md) | On 3.14, a name not yet assigned in an enclosing function raises a bare `ValueError` | bug | low |  |
| [BUG-0049](reports/BUG-0049.md) | A decorated operation is resolved in the wrapper's module | bug | low |  |
| [BUG-0050](reports/BUG-0050.md) | The fallback forgets the function's own type parameters | bug | low |  |
| [BUG-0051](reports/BUG-0051.md) | On 3.14, the fallback loses types declared in the component's body | bug | low |  |
| [BUG-0052](reports/BUG-0052.md) | A default for request options is accepted and then ignored | bug | low |  |
| [BUG-0053](reports/BUG-0053.md) | A second request-options parameter silently replaces the first | bug | low |  |
| [BUG-0054](reports/BUG-0054.md) | A failed commit leaves the transaction open and locks other processes out | bug | low |  |
| [BUG-0055](reports/BUG-0055.md) | A `CODECS` key with a parameter never matches, and case can undo an override | bug | low |  |
| [BUG-0057](reports/BUG-0057.md) | `host=""` silently uses the class's `HOST` | bug | low |  |
| [BUG-0058](reports/BUG-0058.md) | Client `params=` and `QUERY_PARAMS` reach the URL as their Python `repr` | bug | low |  |
| [BUG-0059](reports/BUG-0059.md) | `ADAPTER` set to an instance raises a bare `TypeError` | bug | low |  |
| [BUG-0060](reports/BUG-0060.md) | `cache=`, `retry=` and `CODECS` values are not checked | bug | low |  |
| [BUG-0062](reports/BUG-0062.md) | A column named twice silently loses its first values | bug | low |  |
| [BUG-0063](reports/BUG-0063.md) | A quote that is never closed swallows the rest of the file | bug | low |  |
| [BUG-0064](reports/BUG-0064.md) | `decode` replaces escaped bytes with U+FFFD and ignores the charset for them | bug | low |  |
| [BUG-0065](reports/BUG-0065.md) | A charset Python knows but Expat does not makes a valid XML body fail | bug | low |  |
| [BUG-0066](reports/BUG-0066.md) | Two attributes with the same local name lose one value | bug | low |  |
| [BUG-0067](reports/BUG-0067.md) | A component's `ERRORS` is not checked | bug | low |  |
| [BUG-0069](reports/BUG-0069.md) | A deadline that cuts short the reading of a rejected stream raises `EndpointTimeoutError` | bug | low |  |
| [BUG-0070](reports/BUG-0070.md) | A codec that does not write UTF-8 for a `text/` type leaks `UnicodeDecodeError` | bug | low |  |
| [BUG-0071](reports/BUG-0071.md) | After a redirect, a 304 can return the body of another URL | bug | low |  |
| [BUG-0072](reports/BUG-0072.md) | A 304's `Content-Type` and `Content-Length` replace those of the stored body | bug | low |  |
| [BUG-0073](reports/BUG-0073.md) | A rejected response can no longer be copied or pickled | bug | low |  |
| [BUG-0074](reports/BUG-0074.md) | A response fetched after a renewal is cached under the refused credential's key | bug | low | Fixed by engine.exchange-01; still add its test |
| [BUG-0075](reports/BUG-0075.md) | A redirect to a bad port raises `RequestValidationError` after the request was sent | bug | low |  |
| [BUG-0076](reports/BUG-0076.md) | A `bytearray` or `memoryview` in a multipart tuple raises a raw `AttributeError` | bug | low |  |
| [BUG-0077](reports/BUG-0077.md) | `options.params` values reach the URL as their Python `repr` | bug | low |  |
| [BUG-0078](reports/BUG-0078.md) | An enum member used as a parameter name is sent as `Op.GTE` | bug | low |  |
| [BUG-0079](reports/BUG-0079.md) | A malformed placeholder in a complete URL is sent as text | bug | low |  |
| [BUG-0080](reports/BUG-0080.md) | The unknown-placeholder error shows a URL's password | bug | low |  |
| [BUG-0081](reports/BUG-0081.md) | A second awaited read after a failed read returns an empty body | bug | low |  |
| [BUG-0082](reports/BUG-0082.md) | A charset that does not give text leaks a raw exception from iter_lines | bug | low |  |
| [BUG-0083](reports/BUG-0083.md) | UTF-16 or UTF-32 without a byte order mark: raw UnicodeError on 3.12, and text() reads what iter_lines refuses | bug | low |  |
| [BUG-0084](reports/BUG-0084.md) | Per-call time limits are not checked | bug | low |  |
| [BUG-0085](reports/BUG-0085.md) | hide_credentials shows the password of some malformed URLs | bug | low |  |
| [BUG-0086](reports/BUG-0086.md) | An enum flag is sent as its separate bits, dropped, or fails | bug | low |  |
| [BUG-0087](reports/BUG-0087.md) | A mapping's keys are written as Python text | bug | low |  |
| [BUG-0088](reports/BUG-0088.md) | `with_headers` drops a header whose value is `None` instead of refusing it | bug | low |  |
| [BUG-0089](reports/BUG-0089.md) | An oversized number in a date header raises `OverflowError` | bug | low |  |
| [BUG-0090](reports/BUG-0090.md) | `text()` lets a raw error out for some charsets | bug | low | Fixed by messages.text-01; still add its test |
| [BUG-0091](reports/BUG-0091.md) | An empty `Content-Type` is not treated as unlabelled | bug | low |  |
| [BUG-0092](reports/BUG-0092.md) | A second read after a failed read returns an empty body | bug | low |  |
| [BUG-0093](reports/BUG-0093.md) | Path errors show a URL's password and query | bug | low |  |
| [BUG-0095](reports/BUG-0095.md) | `@namespace` without parentheses silently makes a method | bug | low |  |
| [BUG-0096](reports/BUG-0096.md) | A `type` alias of a component is called "not a Namespace or Resource" | bug | low |  |
| [BUG-0097](reports/BUG-0097.md) | `Query(spread=True, send_none=True)` sends the Python parameter name | bug | low |  |
| [BUG-0099](reports/BUG-0099.md) | A lower-case method on a declared operation is never cached or redirected | bug | low |  |
| [BUG-0100](reports/BUG-0100.md) | `errors=` on an operation is not checked | bug | low |  |
| [BUG-0103](reports/BUG-0103.md) | A bound call reports a signature that still has `self` | bug | low |  |
| [BUG-0104](reports/BUG-0104.md) | An `items` property that fails is reported as missing, and its error is lost | bug | low |  |
| [BUG-0105](reports/BUG-0105.md) | A bare `Param` marker fails with an empty `NotImplementedError` | bug | low |  |
| [BUG-0106](reports/BUG-0106.md) | A reading with no limit prints as `9/None requests remaining` | bug | low |  |
| [BUG-0107](reports/BUG-0107.md) | A fraction of a second is cut off, so the wait ends too early | bug | low |  |
| [BUG-0108](reports/BUG-0108.md) | Ten successes do not earn back one retry | bug | low |  |
| [BUG-0111](reports/BUG-0111.md) | A route that names a host hides the scripted answer | bug | low |  |
| [BUG-0112](reports/BUG-0112.md) | A closed mock stream can still be read | bug | low |  |
| [BUG-0114](reports/BUG-0114.md) | A wrong `Content-Length` header lets a raw `h11` error escape | bug | low |  |
| [BUG-0115](reports/BUG-0115.md) | The refusal of a bad URL can quote part of its password | bug | low |  |
| [BUG-0116](reports/BUG-0116.md) | A server can remove a cookie the caller gave | bug | low |  |
| [BUG-0118](reports/BUG-0118.md) | Awaited-only library names pass through and the twin fails when run | bug | low |  |
| [BUG-0119](reports/BUG-0119.md) | `asyncio` under another name is not refused | bug | low |  |
| [BUG-0120](reports/BUG-0120.md) | `typing.Awaitable[int]` becomes `typing.int` | bug | low |  |
| [BUG-0121](reports/BUG-0121.md) | A source with a byte order mark is refused as invalid Python | bug | low |  |
| [BUG-0129](reports/BUG-0129.md) | A `type` alias that names itself makes a call hang for ever | bug | low |  |
| [BUG-0130](reports/BUG-0130.md) | A field typed as an ordinary `Protocol` raises a bare `TypeError` | bug | low |  |
| [BUG-0131](reports/BUG-0131.md) | A type parameter's default can leave a field as plain dictionaries, or refuse a class that never uses it | bug | low |  |
| [BUG-0132](reports/BUG-0132.md) | A subclass of a generic model with a `Final` or open-ended tuple field raises a bare `TypeError` | bug | low | Not the blocked adapters.generics-03 of hunt 001, which is adapters.generics-02 here |
| [BUG-0133](reports/BUG-0133.md) | With `MsgspecAdapter`, a value the model or msgspec refuses can let a raw Python error out | bug | low |  |
| [BUG-0138](reports/BUG-0138.md) | An API key named by an enum member is sent under the wrong query name | bug | low |  |
| [BUG-0149](reports/BUG-0149.md) | Uploading a file opened with an async library fails with a raw `TypeError` halfway through the request | bug | low |  |
| [BUG-0150](reports/BUG-0150.md) | A streamed text body of one or two broken bytes reads as empty instead of failing | bug | low |  |
| [BUG-0152](reports/BUG-0152.md) | Query parameters or a form body that contain themselves raise a raw `RecursionError` | bug | low |  |
| [BUG-0153](reports/BUG-0153.md) | Spreading very long or deeply nested bytes raises a raw Python error | bug | low |  |
| [BUG-0154](reports/BUG-0154.md) | A custom `Param` for the query passes `check_operations`, then every call raises an empty `AssertionError` | bug | low |  |
| [BUG-0155](reports/BUG-0155.md) | A `Decimal` retry delay is accepted, then the first retry fails with a raw `TypeError` | bug | low |  |
| [BUG-0156](reports/BUG-0156.md) | A manifest with a blank content type serves the response with that blank type | bug | low |  |
| [BUG-0159](reports/BUG-0159.md) | A test can pass saying a credential was not sent, when it was, by asking `headers.keys()`, `items()`, `copy()` or `pop()` | bug | low |  |
| [BUG-0160](reports/BUG-0160.md) | The mock transport crashes with a raw `ValueError` on a URL whose user name or password holds a bracket | bug | low |  |
| [BUG-0162](reports/BUG-0162.md) | On Python 3.14, a transport class is met with a raw `NameError` when `send` has an annotation imported for type checking only | bug | low |  |
| [COMPATIBILITY-0001](reports/COMPATIBILITY-0001.md) | On the oldest supported msgspec, sending an enum of floats raises a raw `EncodeError` | compatibility | low |  |
| [COMPATIBILITY-0002](reports/COMPATIBILITY-0002.md) | On the oldest supported msgspec, a huge whole number for a `float` field raises a raw `SystemError` | compatibility | low |  |
| [CONCURRENCY-0001](reports/CONCURRENCY-0001.md) | A cache entry stored at the moment its old one expires can be deleted with it | concurrency | low | Legitimate: a stored value is lost. The report's MemoryCache half leaves a small gap. Close it with  |
| [CONTRACT-0007](reports/CONTRACT-0007.md) | `convert` promises text is read as the declared scalar, and two shipped adapters do not do it | contract | low |  |
| [CONTRACT-0008](reports/CONTRACT-0008.md) | A PydanticAdapter client is told that StdlibAdapter cannot write the value | contract | low |  |
| [CONTRACT-0010](reports/CONTRACT-0010.md) | The advice tells a registry user to use the registry | contract | low |  |
| [CONTRACT-0011](reports/CONTRACT-0011.md) | The models guide says a dataclass field holding `None` is omitted | contract | low |  |
| [CONTRACT-0012](reports/CONTRACT-0012.md) | A long `Decimal` sent as a JSON number is rounded, and no page says so | contract | low |  |
| [CONTRACT-0013](reports/CONTRACT-0013.md) | A type Pydantic cannot build raises a raw Pydantic error | contract | low |  |
| [CONTRACT-0015](reports/CONTRACT-0015.md) | A body that mixes libraries raises `DefinitionError` naming `<class 'list'>` | contract | low |  |
| [CONTRACT-0017](reports/CONTRACT-0017.md) | The docstring offers `NoAuth` for operations, where it sends the credential | contract | low |  |
| [CONTRACT-0019](reports/CONTRACT-0019.md) | The two-marker error does not name the operation or parameter | contract | low |  |
| [CONTRACT-0020](reports/CONTRACT-0020.md) | The inference rule is pointed to in the wrong place and misstated | contract | low |  |
| [CONTRACT-0021](reports/CONTRACT-0021.md) | The protocol does not say what `ttl=None` means, the only value the client passes | contract | low |  |
| [CONTRACT-0022](reports/CONTRACT-0022.md) | `Codec.encode` does not say a `text/` codec must return UTF-8 | contract | low |  |
| [CONTRACT-0023](reports/CONTRACT-0023.md) | A body that is not a list gives a confusing error, or an empty body | contract | low |  |
| [CONTRACT-0024](reports/CONTRACT-0024.md) | A lone surrogate escapes as `UnicodeEncodeError` | contract | low |  |
| [CONTRACT-0025](reports/CONTRACT-0025.md) | `encode` lets `UnicodeEncodeError` out | contract | low |  |
| [CONTRACT-0026](reports/CONTRACT-0026.md) | `encode` refuses a mapping and says it must be a mapping | contract | low |  |
| [CONTRACT-0027](reports/CONTRACT-0027.md) | The `doctype` docstring says entities are not expanded, but they are | contract | low |  |
| [CONTRACT-0028](reports/CONTRACT-0028.md) | `lists="entry"` is accepted and does nothing | contract | low |  |
| [CONTRACT-0029](reports/CONTRACT-0029.md) | `bind` gives an unnamed error for a refused value of a fixed name | contract | low |  |
| [CONTRACT-0030](reports/CONTRACT-0030.md) | `on_request` is also called for the resend after a renewal | contract | low |  |
| [CONTRACT-0031](reports/CONTRACT-0031.md) | `DefinitionError` docstring leaves out the `bind` errors | contract | low |  |
| [CONTRACT-0032](reports/CONTRACT-0032.md) | `RequestError` says it covers sending, but a failed send is not one | contract | low |  |
| [CONTRACT-0033](reports/CONTRACT-0033.md) | `ResponseValidationError` docstring leaves out `unwrap` failures | contract | low |  |
| [CONTRACT-0034](reports/CONTRACT-0034.md) | `TransportError` docstring says no response arrived and the cause is always kept | contract | low |  |
| [CONTRACT-0035](reports/CONTRACT-0035.md) | The docstring leaves out DefinitionError | contract | low |  |
| [CONTRACT-0037](reports/CONTRACT-0037.md) | Nothing says that `style` is ignored inside a mapping | contract | low |  |
| [CONTRACT-0038](reports/CONTRACT-0038.md) | `Request.url` can hold a query, and its docstring says it never does | contract | low |  |
| [CONTRACT-0039](reports/CONTRACT-0039.md) | `is_idempotent` says it covers the whole request, but reads only the method | contract | low |  |
| [CONTRACT-0040](reports/CONTRACT-0040.md) | `Request.timeout` does not say it may be infinite | contract | low |  |
| [CONTRACT-0041](reports/CONTRACT-0041.md) | Two docstrings name things that are not there | contract | low |  |
| [CONTRACT-0042](reports/CONTRACT-0042.md) | `same_segment` calls values alike that are written differently | contract | low |  |
| [CONTRACT-0043](reports/CONTRACT-0043.md) | A refused value for a fixed parameter does not name the parameter | contract | low |  |
| [CONTRACT-0044](reports/CONTRACT-0044.md) | The public `closed` attribute is not documented | contract | low |  |
| [CONTRACT-0045](reports/CONTRACT-0045.md) | A template built directly has no placeholders | contract | low |  |
| [CONTRACT-0047](reports/CONTRACT-0047.md) | PARAM_PATTERN's docstring promises Python identifiers | contract | low |  |
| [CONTRACT-0048](reports/CONTRACT-0048.md) | A malformed mount path is not refused until first use | contract | low |  |
| [CONTRACT-0049](reports/CONTRACT-0049.md) | `.items()` is rejected for a page annotated `\| None` | contract | low |  |
| [CONTRACT-0050](reports/CONTRACT-0050.md) | `pages` does not say a failing `next_page` raises `PaginationError` | contract | low |  |
| [CONTRACT-0051](reports/CONTRACT-0051.md) | A walk that follows a link drops `options.params`, and the guide says it keeps them | contract | low |  |
| [CONTRACT-0053](reports/CONTRACT-0053.md) | `encoder` is documented as per item, but `Path` and `Header` pass it the whole value | contract | low |  |
| [CONTRACT-0054](reports/CONTRACT-0054.md) | `Param.alias` docstring is false for `Header` | contract | low |  |
| [CONTRACT-0055](reports/CONTRACT-0055.md) | Docstring says multipart sends the value "as files" | contract | low |  |
| [CONTRACT-0056](reports/CONTRACT-0056.md) | `should_retry` returning False does not stop a rate limit read from another status | contract | low |  |
| [CONTRACT-0057](reports/CONTRACT-0057.md) | `statuses` is missing from the class docstring | contract | low |  |
| [CONTRACT-0058](reports/CONTRACT-0058.md) | A fallback's response carries no request | contract | low |  |
| [CONTRACT-0059](reports/CONTRACT-0059.md) | A transport that made and closed its own client says to lend it an open one | contract | low |  |
| [CONTRACT-0061](reports/CONTRACT-0061.md) | A component mounted as it is does not use its own default model | contract | low | Read binding.generics-01 before fixing: whichever lands second needs `if own:` before the second `fi |
| [CONTRACT-0062](reports/CONTRACT-0062.md) | With `MsgspecAdapter`, a typing mistake in a model's annotation raises a raw `SyntaxError` | contract | low |  |
| [CONTRACT-0067](reports/CONTRACT-0067.md) | A timeout while renewing a token is reported as the call's deadline | contract | low |  |
| [CONTRACT-0077](reports/CONTRACT-0077.md) | The `paginate` docstring promises a stop that does not always come | contract | low |  |
| [CONTRACT-0078](reports/CONTRACT-0078.md) | A retry setting with an enormous number fails with a raw Python error | contract | low |  |
| [DOCS-0001](reports/DOCS-0001.md) | An AsyncClient used in a second `asyncio.run` fails, and no guide says so | docs | low |  |
| [DOCS-0003](reports/DOCS-0003.md) | The `ConfigurationError` description leaves out an adapter that has no `convert()` | docs | low |  |
| [DOCS-0004](reports/DOCS-0004.md) | The docs say a `RequestValidationError` never leaves the process, but for a wrong `Content-Length` the server has already had the request | docs | low |  |
| [OTHER-0001](reports/OTHER-0001.md) | A pause on a busy machine makes the generated-input tests fail at random | other | low |  |
| [PERFORMANCE-0003](reports/PERFORMANCE-0003.md) | Choosing the library for a body costs ten times as much as writing it | performance | low |  |
| [PERFORMANCE-0004](reports/PERFORMANCE-0004.md) | Plain scalars go through the whole type dispatch | performance | low |  |
| [PERFORMANCE-0005](reports/PERFORMANCE-0005.md) | Every element's full text is joined, then usually thrown away | performance | low |  |
| [SIMPLICITY-0001](reports/SIMPLICITY-0001.md) | The `Required` and `NotRequired` branch is never used | simplicity | low |  |
| [SIMPLICITY-0002](reports/SIMPLICITY-0002.md) | `status_error` has an `overrides` parameter that only tests use | simplicity | low |  |
| [TEST-0003](reports/TEST-0003.md) | No test checks the bytes `DictAdapter.encode` writes | test | low |  |
| [TEST-0004](reports/TEST-0004.md) | No test checks datetime, time or set output, or that a dataclass class is refused | test | low |  |
| [TEST-0005](reports/TEST-0005.md) | Nothing checks that a dataclass can name a class declared in its own body | test | low |  |
| [TEST-0006](reports/TEST-0006.md) | No test that a written argument beats a default | test | low |  |
| [TEST-0007](reports/TEST-0007.md) | No test that filling keeps Annotated metadata | test | low |  |
| [TEST-0008](reports/TEST-0008.md) | No test of the UnionType rebuild on Python 3.12 | test | low |  |
| [TEST-0010](reports/TEST-0010.md) | No test of a class with a filled base and then a bare one | test | low |  |
| [TEST-0011](reports/TEST-0011.md) | No test sends a `type` alias of a model to the registry | test | low |  |
| [TEST-0012](reports/TEST-0012.md) | Models in a dict, tuple, set, or after the first item are not tested with the registry | test | low |  |
| [TEST-0013](reports/TEST-0013.md) | Nothing checks that JSON decoding is strict | test | low |  |
| [TEST-0015](reports/TEST-0015.md) | No test checks which encodings are read, which are refused, or that numbers stay floats | test | low |  |
| [TEST-0016](reports/TEST-0016.md) | No test checks coercion, the error cause, caching or non-model values | test | low |  |
| [TEST-0017](reports/TEST-0017.md) | No test registers two rules | test | low |  |
| [TEST-0018](reports/TEST-0018.md) | No test checks that the registry keeps its adapters | test | low |  |
| [TEST-0020](reports/TEST-0020.md) | Several promised behaviors have no test | test | low |  |
| [TEST-0021](reports/TEST-0021.md) | Nothing tests which URL query names count | test | low |  |
| [TEST-0022](reports/TEST-0022.md) | Nothing tests a colon in the password or a non-ASCII one | test | low |  |
| [TEST-0023](reports/TEST-0023.md) | Nothing tests a custom scheme | test | low |  |
| [TEST-0024](reports/TEST-0024.md) | Nothing tests that a class with two type parameters is refused | test | low |  |
| [TEST-0025](reports/TEST-0025.md) | Much of the fallback and the receiver check has no test | test | low |  |
| [TEST-0026](reports/TEST-0026.md) | Nothing tests that only a path argument is left to a bound value | test | low |  |
| [TEST-0027](reports/TEST-0027.md) | Several refusals and marker forms have no test | test | low |  |
| [TEST-0028](reports/TEST-0028.md) | Nothing checks that the methods of AsyncCache are awaited | test | low |  |
| [TEST-0029](reports/TEST-0029.md) | Nothing checks that `delete` and `clear` are saved | test | low |  |
| [TEST-0030](reports/TEST-0030.md) | Nothing tests the client's error map on awaited `request` and `follow` | test | low |  |
| [TEST-0031](reports/TEST-0031.md) | Nothing tests that a client's own settings win over the defaults | test | low |  |
| [TEST-0032](reports/TEST-0032.md) | Nothing tests `bound=` on the client's own URLs | test | low |  |
| [TEST-0033](reports/TEST-0033.md) | Three promises of the checks are untested | test | low |  |
| [TEST-0034](reports/TEST-0034.md) | Tests miss a long row after the first, and a list row | test | low |  |
| [TEST-0035](reports/TEST-0035.md) | No test in `tests` checks the order of the codec lookup | test | low |  |
| [TEST-0036](reports/TEST-0036.md) | Nothing in `tests` checks that `application/csv` has a codec | test | low |  |
| [TEST-0037](reports/TEST-0037.md) | No test refuses a DOCTYPE without an internal subset | test | low |  |
| [TEST-0038](reports/TEST-0038.md) | No test checks attribute namespaces, stripping, or the `ValueError` path | test | low |  |
| [TEST-0039](reports/TEST-0039.md) | Nothing tests that `request` on a component with its own `HOST` sends credentials | test | low |  |
| [TEST-0040](reports/TEST-0040.md) | Nothing tests that the nearest `HOST`, `AUTH` and `ERRORS` win | test | low |  |
| [TEST-0041](reports/TEST-0041.md) | Nothing tests that a component inherits its base class's `ERRORS` | test | low |  |
| [TEST-0042](reports/TEST-0042.md) | A component's own `request` is barely tested | test | low |  |
| [TEST-0043](reports/TEST-0043.md) | No test covers a text body under JSON, a model sent through a codec, or another multipart type | test | low |  |
| [TEST-0044](reports/TEST-0044.md) | Nothing checks that a blocking client closes the engine when a step is interrupted | test | low |  |
| [TEST-0045](reports/TEST-0045.md) | No test covers three rules of revalidation | test | low |  |
| [TEST-0046](reports/TEST-0046.md) | Error bodies read by a codec are only half tested | test | low |  |
| [TEST-0047](reports/TEST-0047.md) | Nothing checks that a 303 drops the query and the upload | test | low |  |
| [TEST-0048](reports/TEST-0048.md) | Nothing checks a redirected HEAD, or a 401 the call accepts | test | low |  |
| [TEST-0049](reports/TEST-0049.md) | No test covers text content or an over-long file tuple | test | low |  |
| [TEST-0050](reports/TEST-0050.md) | Nothing checks renewal nested through a second client | test | low |  |
| [TEST-0051](reports/TEST-0051.md) | No test follows a relative link under a host with a path, or a bad link with a password | test | low |  |
| [TEST-0052](reports/TEST-0052.md) | No test covers an optional `type` alias, `Optional` on 3.12, or a `null` body for a model that allows it | test | low |  |
| [TEST-0053](reports/TEST-0053.md) | The status table is tested against itself | test | low |  |
| [TEST-0054](reports/TEST-0054.md) | No test checks two promises of `combine_errors` | test | low |  |
| [TEST-0055](reports/TEST-0055.md) | Bound values and the scheme check are not tested | test | low |  |
| [TEST-0057](reports/TEST-0057.md) | Nothing checks that closing twice releases once | test | low |  |
| [TEST-0059](reports/TEST-0059.md) | No test drops the byte order mark when the header names UTF-8 | test | low |  |
| [TEST-0060](reports/TEST-0060.md) | Space before `;` in a media type is not tested | test | low |  |
| [TEST-0061](reports/TEST-0061.md) | Nothing checks that the key, headers and params stay out of `repr` | test | low |  |
| [TEST-0062](reports/TEST-0062.md) | No test fails if same_origin ignores the scheme | test | low |  |
| [TEST-0063](reports/TEST-0063.md) | Encoders in mappings, other mapping types and several refusals are not tested | test | low |  |
| [TEST-0064](reports/TEST-0064.md) | Tests miss who wins in `with_headers`, and which uploads may be repeated | test | low |  |
| [TEST-0065](reports/TEST-0065.md) | No test covers a date without a time zone | test | low |  |
| [TEST-0066](reports/TEST-0066.md) | Only `:` of the literal path characters is tested | test | low |  |
| [TEST-0067](reports/TEST-0067.md) | Nothing tests what `same_segment` treats as alike | test | low |  |
| [TEST-0068](reports/TEST-0068.md) | Nothing checks that a failed loop closes the stream | test | low |  |
| [TEST-0069](reports/TEST-0069.md) | Nothing checks that lines which cannot be read close the stream | test | low |  |
| [TEST-0070](reports/TEST-0070.md) | Nothing checks that read() keeps the status and headers | test | low |  |
| [TEST-0071](reports/TEST-0071.md) | Nothing checks that closing twice releases once | test | low |  |
| [TEST-0073](reports/TEST-0073.md) | Name characters, extra slashes and render messages are not tested | test | low |  |
| [TEST-0074](reports/TEST-0074.md) | No test checks that a charset is matched by codec, not by spelling | test | low |  |
| [TEST-0075](reports/TEST-0075.md) | A positional `resource` path is not really tested | test | low | Still applies to @mount after proposal 022: ignoring its positional path fails no test. Test-only fi |
| [TEST-0076](reports/TEST-0076.md) | No test checks what a child mount inherits from a fixed parent | test | low |  |
| [TEST-0077](reports/TEST-0077.md) | Nothing tests `send_none`, `None` spread fields or a spread `encoder=` | test | low |  |
| [TEST-0078](reports/TEST-0078.md) | Nothing in `tests` checks `auth=` on an operation | test | low |  |
| [TEST-0079](reports/TEST-0079.md) | Nothing tests that two components at one path keep their own plan | test | low |  |
| [TEST-0080](reports/TEST-0080.md) | Nothing checks the type of an `async def` declaration | test | low |  |
| [TEST-0081](reports/TEST-0081.md) | Nothing type-checks a page whose items may be `None` | test | low |  |
| [TEST-0082](reports/TEST-0082.md) | The `.items()` overload for a plain list is not checked | test | low |  |
| [TEST-0083](reports/TEST-0083.md) | Most rules for telling pages apart, and for what a link GET carries, are untested | test | low |  |
| [TEST-0084](reports/TEST-0084.md) | Nothing tests that an empty body needs no media type | test | low |  |
| [TEST-0085](reports/TEST-0085.md) | No test checks that an awaited page is fetched only when the loop reaches it | test | low |  |
| [TEST-0086](reports/TEST-0086.md) | No test follows a token of `0` | test | low |  |
| [TEST-0087](reports/TEST-0087.md) | No test checks that a refused page is never requested | test | low |  |
| [TEST-0088](reports/TEST-0088.md) | No test checks every underscore is replaced, or that an alias is kept as written | test | low |  |
| [TEST-0089](reports/TEST-0089.md) | No test checks the values of `Location` | test | low |  |
| [TEST-0091](reports/TEST-0091.md) | No test pins when it waits, or that the wait is never negative | test | low |  |
| [TEST-0092](reports/TEST-0092.md) | No test checks that a newer reading replaces the old one | test | low |  |
| [TEST-0093](reports/TEST-0093.md) | Nothing checks that a capacity or refill of zero is accepted | test | low |  |
| [TEST-0094](reports/TEST-0094.md) | Nothing checks that threads sharing a budget cannot overspend it | test | low |  |
| [TEST-0095](reports/TEST-0095.md) | Nothing checks that the wait is random below the bound | test | low |  |
| [TEST-0096](reports/TEST-0096.md) | Nothing checks the listed method, or that an OperationInfo goes in a set | test | low |  |
| [TEST-0097](reports/TEST-0097.md) | Nothing checks that a route's own content type wins | test | low |  |
| [TEST-0098](reports/TEST-0098.md) | Nothing checks blank query values, query order, host case, method case or the hidden password | test | low |  |
| [TEST-0099](reports/TEST-0099.md) | Nothing checks that a mock stream's head has no body | test | low |  |
| [TEST-0100](reports/TEST-0100.md) | No test shows that the async transport installs the log filter | test | low |  |
| [TEST-0102](reports/TEST-0102.md) | No test covers a response header that arrives twice | test | low |  |
| [TEST-0103](reports/TEST-0103.md) | No test reads the headers of a stream | test | low |  |
| [TEST-0104](reports/TEST-0104.md) | No test checks that the filter is added once | test | low |  |
| [TEST-0105](reports/TEST-0105.md) | Several rewrite and file guarantees have no test | test | low |  |
| [TEST-0106](reports/TEST-0106.md) | No test guards reading a name from the function a resource is declared in | test | low |  |
| [TEST-0107](reports/TEST-0107.md) | If the protection against a hostile `Link` header is lost, the tests still pass, only a minute slower | test | low |  |
| [TEST-0108](reports/TEST-0108.md) | Nothing tests that a later page's own header wins over the first page's | test | low |  |
| [TEST-0109](reports/TEST-0109.md) | No test checks `send_none` on an ordinary parameter name | test | low |  |
| [TEST-0110](reports/TEST-0110.md) | The timeout test can fail on a busy machine with nothing wrong | test | low |  |
| [TEST-0113](reports/TEST-0113.md) | The slow-answer timeout was too short | test | low |  |
| [TEST-0114](reports/TEST-0114.md) | A second Aliased definition hid the first | test | low |  |

## Stale

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [BUG-0056](reports/BUG-0056.md) | A namespace named `request` or `follow` hides the client's method | bug | low | Proposal 022 (ff2251d) reserves request, follow and close on both clients; un-reserving any of them  |
| [TEST-0009](reports/TEST-0009.md) | No test that unchanged annotations are returned as they are | test | low | Removing the early return now fails 15 tests, among them test_a_final_field_is_built_into_its_type ( |
| [TEST-0014](reports/TEST-0014.md) | Nothing checks that `encode` maps a `ValueError` | test | low | Dropping ValueError from encode now fails test_a_float_json_cannot_hold_is_not_sent_as_null (checked |
| [TEST-0056](reports/TEST-0056.md) | Nothing checks that a failed or cancelled bare loop closes the stream | test | low | Already caught by test_a_loop_that_fails_closes_the_stream[awaited-*] and test_an_awaited_read_that_ |
| [TEST-0058](reports/TEST-0058.md) | Nothing checks that leaving the with block closes an unread stream | test | low | Already caught by test_a_break_leaves_an_awaited_stream_open_until_the_block_ends and test_an_awaite |
| [TEST-0072](reports/TEST-0072.md) | Nothing checks what leaving the with block does | test | low | Mutations 19 and 20 are caught in both modes at d34503d by test_leaving_a_stream_early_closes_it, te |
| [TEST-0090](reports/TEST-0090.md) | Nothing tests what `send_none` does, or that `spread` drops `None` | test | low | Already caught: send_none by test_an_empty_parameter_with_an_enum_name_is_named_by_its_value (added  |
| [TEST-0101](reports/TEST-0101.md) | No test checks that a streamed call's query stays out of the log | test | low | Already caught by examples/httpbin test_no_logger_shows_a_query_or_a_password[sync-stream] and [asyn |

## Duplicate

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|

## Rejected

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [BUG-0171](reports/BUG-0171.md) | An unparameterized generic base leaves a dictionary unconverted | bug | low | Expected Any for bare base per 002 adapters.generics Checked |
| [CONTRACT-0080](reports/CONTRACT-0080.md) | A non-bool `auth=` or `AUTH` is accepted and counts as true | contract | low | the behavior is real, but both names are typed `bool \| None` and `mypy --strict` refuses `NoAuth()`  |
| [SIMPLICITY-0003](reports/SIMPLICITY-0003.md) | The bytes check in `query_scalar` can never decide anything | simplicity | low | Not worth changing: not worth fixing: the explicit bytes check states the documented refusal (`bytes |
