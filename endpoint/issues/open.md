# Open issues

Generated from reports. Closed issues: [closed.md](closed.md).

| Status | Count |
|---|---:|
| unverified | 11 |
| open | 35 |
| blocked | 2 |
| deferred | 1 |
| Total | 49 |

| Type | Serious | High | Medium | Low | Total |
|---|---:|---:|---:|---:|---:|
| bug | 0 | 0 | 0 | 29 | 29 |
| contract | 0 | 0 | 0 | 14 | 14 |
| security | 0 | 0 | 0 | 1 | 1 |
| concurrency | 0 | 0 | 0 | 0 | 0 |
| resource | 0 | 0 | 0 | 0 | 0 |
| performance | 0 | 0 | 0 | 0 | 0 |
| compatibility | 0 | 0 | 0 | 0 | 0 |
| typing | 0 | 0 | 0 | 0 | 0 |
| test | 0 | 0 | 0 | 3 | 3 |
| docs | 0 | 0 | 0 | 2 | 2 |
| simplicity | 0 | 0 | 0 | 0 | 0 |
| boundary | 0 | 0 | 0 | 0 | 0 |
| naming | 0 | 0 | 0 | 0 | 0 |
| other | 0 | 0 | 0 | 0 | 0 |

## Unverified

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [BUG-0183](reports/BUG-0183.md) | The `Awaitable[...]` rewrite reaches across literals and silently empties them | bug | low | Found while checking BUG-0167 (54a0a0f). Older than that commit: base 52ba996 does the same. |
| [BUG-0184](reports/BUG-0184.md) | On 3.14, a member named after a type goes into a generic Pydantic model as its argument | bug | low | Found while checking BUG-0140 and BUG-0142. Base 52ba996 does the same. BUG-0142 at c324de0 brings t |
| [BUG-0185](reports/BUG-0185.md) | A `Host` header given to `HTTPXTransport(headers=)` is still sent to a different server after a redirect | bug | low | Found while fixing BUG-0147, which covers only headers the request itself carries |
| [BUG-0186](reports/BUG-0186.md) | The converter renames your own `.anext()` method call when a space or line break follows the dot | bug | low | Found while fixing BUG-0168 on ep17/twins |
| [BUG-0187](reports/BUG-0187.md) | `PydanticAdapter` sends a standard dataclass in an `Any` field by its Python names | bug | low | Found while repairing BUG-0135, which keeps this behavior on purpose. Present at base 52ba996 |
| [BUG-0188](reports/BUG-0188.md) | A redirected GET upload whose `seek` refuses still sends an empty file, and one whose `seekable()` raises leaks that error | bug | low | Found while checking BUG-0148, whose approved sketch behaves the same |
| [BUG-0189](reports/BUG-0189.md) | Over HTTP/2 a response status that is not a number raises a raw `ValueError` | bug | low | Found by the fixer of BUG-0163 (batch 9) |
| [BUG-0190](reports/BUG-0190.md) | Over HTTP/2 a header with an empty name raises a raw `IndexError` | bug | low | Found by the checker of batch 9; the same before and after it |
| [CONTRACT-0081](reports/CONTRACT-0081.md) | With `PydanticAdapter` or `MsgspecAdapter`, a standard `Reference[Species]` forgets what it leads to | contract | low | Found while checking BUG-0135. Base 52ba996 does the same. BUG-0135 at 037555d brings it to `StdlibA |
| [CONTRACT-0082](reports/CONTRACT-0082.md) | A transport takes `inf`, NaN or a negative timeout, and the blocking one then fails with a raw error | contract | low |  |
| [TEST-0115](reports/TEST-0115.md) | Three adapter tests fail on Pydantic 2.7 to 2.13, which the compatibility page supports | test | low | Found while checking ep17/adapters; the same at base 52ba996. Not run on 2.6, 2.8 or 2.9 |

## Open

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [BUG-0134](reports/BUG-0134.md) | Sending a Pydantic model whose own code fails, or that could not be built, raises a raw error | bug | low | Wider than first reported: a computed field on an ordinary, valid model fails the same way. Catch `N |
| [BUG-0135](reports/BUG-0135.md) | A Pydantic dataclass inside a standard dataclass silently loses its aliased values | bug | low |  |
| [BUG-0136](reports/BUG-0136.md) | `StdlibAdapter` accepts items for a type that says the list is empty | bug | low | Legitimate: the result breaks the declared type, and the other two adapters refuse it. |
| [BUG-0137](reports/BUG-0137.md) | `StdlibAdapter` refuses every valid `Flag` value, and accepts a list in its place | bug | low | The fix is a branch of its own before the `Mapping` one, not a longer exclusion on the `Collection` |
| [BUG-0139](reports/BUG-0139.md) | A `type` alias declared in a generic class gives plain dictionaries instead of models | bug | low |  |
| [BUG-0140](reports/BUG-0140.md) | With an operation named `list`, a class or alias in the component's body is replaced by the module's, or refused | bug | low |  |
| [BUG-0141](reports/BUG-0141.md) | A decorated operation silently uses a class from the decorator's module | bug | low |  |
| [BUG-0142](reports/BUG-0142.md) | Under `from __future__ import annotations`, an encoder defined in the class body is silently replaced by a builtin or module function of the same name | bug | low |  |
| [BUG-0157](reports/BUG-0157.md) | The mock accepts a wrong `Content-Length` on a file upload, which the real transport refuses | bug | low |  |
| [BUG-0158](reports/BUG-0158.md) | The mock accepts a header named twice in different case that the real transport refuses | bug | low |  |
| [BUG-0163](reports/BUG-0163.md) | Over HTTP/2 a broken response raises a raw `h2` error or blames the request | bug | low |  |
| [BUG-0164](reports/BUG-0164.md) | A `Transfer-Encoding` that can never be sent is retried, and the mock accepts it | bug | low |  |
| [BUG-0169](reports/BUG-0169.md) | A module's own `next` or `iter` captures the call the converter writes for `anext` or `aiter` | bug | low |  |
| [BUG-0173](reports/BUG-0173.md) | Struct and string subclass fail together | bug | low |  |
| [BUG-0174](reports/BUG-0174.md) | Unhashable set member raises DefinitionError on old msgspec | bug | low |  |
| [BUG-0176](reports/BUG-0176.md) | One-shot Collection parameters disappear | bug | low |  |
| [BUG-0177](reports/BUG-0177.md) | Deep Pydantic enum input raises RecursionError | bug | low |  |
| [BUG-0179](reports/BUG-0179.md) | A deeply nested dotted Awaitable survives conversion | bug | low |  |
| [BUG-0180](reports/BUG-0180.md) | Misleading blank CSV header diagnostic | bug | low |  |
| [CONTRACT-0063](reports/CONTRACT-0063.md) | `MsgspecAdapter` reports some types it cannot build as a raw error or a bad response | contract | low | Check the type only after a failure. Building it first, as first proposed, let a raw `RecursionError |
| [CONTRACT-0064](reports/CONTRACT-0064.md) | With `PydanticAdapter`, a type that cannot be built can let a raw Python error out | contract | low | Failed its check twice; not merged (09a7cc9 and d1083c5 on endpoint-002/adapters.structure-01). Firs |
| [CONTRACT-0065](reports/CONTRACT-0065.md) | `StdlibAdapter` lets a raw error out for a number of over 4,300 digits or a signalling NaN | contract | low |  |
| [CONTRACT-0066](reports/CONTRACT-0066.md) | `StdlibAdapter` returns a plain `dict` for `Counter`, `OrderedDict` and `defaultdict`, and leaves a `Counter`'s keys as text | contract | low | Legitimate: the result is not the declared class, and a Counter's keys have the wrong type with no e |
| [CONTRACT-0068](reports/CONTRACT-0068.md) | `type_argument` returns `Ts` itself instead of raising when nothing filled it | contract | low |  |
| [CONTRACT-0069](reports/CONTRACT-0069.md) | A generic class whose default is another of its own parameters is not understood | contract | low | Legitimate: a default naming an earlier parameter is valid typing, and Endpoint refuses it. |
| [CONTRACT-0070](reports/CONTRACT-0070.md) | Declaring an operation from a `functools.partial` fails with an unclear `AttributeError` | contract | low | Legitimate: a wrong declaration should raise Endpoint's own error and say what is needed. |
| [CONTRACT-0071](reports/CONTRACT-0071.md) | A client refuses a `Fraction` or `Decimal` time limit that a single call accepts | contract | low |  |
| [CONTRACT-0072](reports/CONTRACT-0072.md) | A redirect to an address that is not valid is reported as a mistake in the caller's request | contract | low |  |
| [CONTRACT-0074](reports/CONTRACT-0074.md) | A time limit that is an enormous number or a deeply nested list fails with a raw Python error | contract | low | Keep `timeout=10**400` working: the test of messages.options-02 asks for it. |
| [CONTRACT-0076](reports/CONTRACT-0076.md) | A mount that fixes a value to `None` over one already set raises the wrong kind of error | contract | low |  |
| [DOCS-0002](reports/DOCS-0002.md) | `url_for` does not say that it raises for a malformed path or a closed client | docs | low |  |
| [DOCS-0007](reports/DOCS-0007.md) | Over HTTP/2, a wrong `Content-Length` gives a different error than documented | docs | low |  |
| [SECURITY-0011](reports/SECURITY-0011.md) | A value filled into the port of an address can send the request to another host | security | low | Legitimate: a value meant for a port can choose the host that receives the request. |
| [TEST-0111](reports/TEST-0111.md) | No test guards the message for a line break in a header that mentions `Content-Length` | test | low | Keep the condition when fixing transports.httpx_messages-02 and -03, which change the same function. |
| [TEST-0112](reports/TEST-0112.md) | Registry fallback guard lacks a regression test | test | low |  |

## Blocked

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [BUG-0168](reports/BUG-0168.md) | The converter leaves `builtins.anext(...)` in the blocking copy, which then fails when it runs | bug | low | Blocked on the owner: see question. Candidates 9b23b10 and 62334aa on ep17/twins failed their checks |
| [CONTRACT-0009](reports/CONTRACT-0009.md) | A class's own parameter defaults are ignored | contract | low | Failed twice and was reverted. Structs, slots and frozen dataclasses, and dataclasses decoded by Pyd |

## Deferred

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [BUG-0170](reports/BUG-0170.md) | A relative next link that points at itself is followed for 1,000 requests | bug | low | Legacy declined. Not a bug. RFC 3986 resolves the link this way, each address is new, and the guide' |
