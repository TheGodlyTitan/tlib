# Open issues

Generated from reports. Closed issues: [closed.md](closed.md).

| Status | Count |
|---|---:|
| unverified | 24 |
| open | 2 |
| blocked | 1 |
| deferred | 1 |
| Total | 28 |

| Type | Serious | High | Medium | Low | Total |
|---|---:|---:|---:|---:|---:|
| bug | 0 | 0 | 0 | 19 | 19 |
| contract | 0 | 0 | 0 | 7 | 7 |
| security | 0 | 0 | 0 | 1 | 1 |
| concurrency | 0 | 0 | 0 | 0 | 0 |
| resource | 0 | 0 | 0 | 0 | 0 |
| performance | 0 | 0 | 0 | 0 | 0 |
| compatibility | 0 | 0 | 0 | 0 | 0 |
| typing | 0 | 0 | 0 | 0 | 0 |
| test | 0 | 0 | 0 | 1 | 1 |
| docs | 0 | 0 | 0 | 0 | 0 |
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
| [BUG-0187](reports/BUG-0187.md) | `PydanticAdapter` sends a standard dataclass in an `Any` field by its Python names | bug | low | Found while repairing BUG-0135. The text below was written before the owner chose option (a) there o |
| [BUG-0188](reports/BUG-0188.md) | A redirected GET upload whose `seek` refuses still sends an empty file, and one whose `seekable()` raises leaks that error | bug | low | Found while checking BUG-0148, whose approved sketch behaves the same |
| [BUG-0189](reports/BUG-0189.md) | Over HTTP/2 a response status that is not a number raises a raw `ValueError` | bug | low | Found by the fixer of BUG-0163 (batch 9) |
| [BUG-0190](reports/BUG-0190.md) | Over HTTP/2 a header with an empty name raises a raw `IndexError` | bug | low | Found by the checker of batch 9; the same before and after it. A second way to a raw IndexError, on |
| [BUG-0191](reports/BUG-0191.md) | Over HTTP/2 threads sharing a client get a raw `KeyError`, or a valid request blamed | bug | low | Found by the checker of batch 9; the code before it does this too |
| [BUG-0192](reports/BUG-0192.md) | A one-shot Collection query argument is sent on the first page only | bug | low | Found while fixing BUG-0176 |
| [BUG-0193](reports/BUG-0193.md) | `StdlibAdapter` accepts items for a `*Ts` model named with no types, `Row[()]` | bug | low | Found while fixing BUG-0136, whose report lists it as not run. It needs files that report does not n |
| [BUG-0194](reports/BUG-0194.md) | A class body that calls your own `anext` or `aiter` method is converted to call the builtin | bug | low | Found while fixing BUG-0169 on ep17/converter. Present before it, since BUG-0166. |
| [BUG-0195](reports/BUG-0195.md) | `typing . Awaitable[int]` with a space after the dot becomes `typing . int` | bug | low | Found while fixing BUG-0179. Older than that fix. |
| [BUG-0196](reports/BUG-0196.md) | A method made global by its class body is not counted as the module's own `next` or `anext` | bug | low | Found while checking BUG-0169 on ep17/converter at 9ae19d8. The aiter half is older, since BUG-0166. |
| [BUG-0197](reports/BUG-0197.md) | The converter writes invalid Python where a name and its `_async` form meet a `global` statement | bug | low | Found by generated modules while fixing BUG-0168. Older than that fix: base 913e693 does the same. |
| [BUG-0198](reports/BUG-0198.md) | The converter merges a variable with its `_async` form, and the copy returns another value | bug | low | Found by generated modules while checking BUG-0168. Older than that fix: base 913e693 does the same. |
| [CONTRACT-0081](reports/CONTRACT-0081.md) | With `PydanticAdapter` or `MsgspecAdapter`, a standard `Reference[Species]` forgets what it leads to | contract | low | Found while checking BUG-0135. Base 52ba996 does the same. BUG-0135 at 037555d brings it to `StdlibA |
| [CONTRACT-0082](reports/CONTRACT-0082.md) | A transport takes `inf`, NaN or a negative timeout, and the blocking one then fails with a raw error | contract | low |  |
| [CONTRACT-0083](reports/CONTRACT-0083.md) | Python 3.12 fails with a raw `AttributeError` for an operation or mount on a builtin | contract | low | Found while fixing CONTRACT-0070, whose files do not include hints.py |
| [CONTRACT-0084](reports/CONTRACT-0084.md) | `type_argument` returns a type that still names an unfilled `*Ts` | contract | low | Found while fixing CONTRACT-0068, which covers a `*Ts` that is the argument itself and not one insid |
| [CONTRACT-0085](reports/CONTRACT-0085.md) | A mount on an operation or a property fails with a raw `AttributeError` or `TypeError` | contract | low | Found while checking CONTRACT-0070, which gave the operation a stricter test than the mount |
| [CONTRACT-0086](reports/CONTRACT-0086.md) | `type_argument` refuses `Row[*tuple[int]]`, which names exactly one type | contract | low | Found while checking CONTRACT-0068. Before it, the answer was `*tuple[int]`, which decodes a list an |
| [SECURITY-0012](reports/SECURITY-0012.md) | A value filled into the end of a host name can send the request to another host | security | low |  |
| [TEST-0115](reports/TEST-0115.md) | Three adapter tests fail on Pydantic 2.7 to 2.13, which the compatibility page supports | test | low | Found while checking ep17/adapters; the same at base 52ba996. Not run on 2.6, 2.8 or 2.9 |

## Open

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [BUG-0135](reports/BUG-0135.md) | A Pydantic dataclass inside a standard dataclass silently loses its aliased values | bug | low | The owner chose (a) on 2026-12-25. Earlier candidates failed their checks and are not merged; a new |
| [BUG-0168](reports/BUG-0168.md) | The converter leaves `builtins.anext(...)` in the blocking copy, which then fails when it runs | bug | low | The owner chose (a) on 2026-12-25. Earlier candidates failed their checks and are not merged; a new |

## Blocked

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [CONTRACT-0009](reports/CONTRACT-0009.md) | A class's own parameter defaults are ignored | contract | low | Failed twice and was reverted. Structs, slots and frozen dataclasses, and dataclasses decoded by Pyd |

## Deferred

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [BUG-0170](reports/BUG-0170.md) | A relative next link that points at itself is followed for 1,000 requests | bug | low | Legacy declined. Not a bug. RFC 3986 resolves the link this way, each address is new, and the guide' |
