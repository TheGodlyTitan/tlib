# Open issues

Generated from reports. Closed issues: [closed.md](closed.md).

| Status | Count |
|---|---:|
| unverified | 46 |
| open | 11 |
| blocked | 1 |
| deferred | 1 |
| Total | 59 |

| Type | Serious | High | Medium | Low | Total |
|---|---:|---:|---:|---:|---:|
| bug | 0 | 0 | 0 | 28 | 28 |
| contract | 0 | 0 | 0 | 9 | 9 |
| security | 0 | 0 | 0 | 1 | 1 |
| concurrency | 0 | 0 | 0 | 0 | 0 |
| resource | 0 | 0 | 0 | 1 | 1 |
| performance | 0 | 0 | 0 | 11 | 11 |
| compatibility | 0 | 0 | 0 | 0 | 0 |
| typing | 0 | 0 | 0 | 5 | 5 |
| test | 0 | 0 | 0 | 4 | 4 |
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
| [BUG-0199](reports/BUG-0199.md) | A complete response whose body does not decompress is a lost connection, and is retried | bug | low | Found while building a client for an API that charges for each request. |
| [BUG-0200](reports/BUG-0200.md) | A CSV header with two unnamed columns silently loses values | bug | low | Found while refactoring CSVCodec.decode. |
| [BUG-0201](reports/BUG-0201.md) | With a cache, a `bytes` query value fails the call with a raw `TypeError` | bug | low | Found by the refactoring review of 2026-12-25, as B1. |
| [BUG-0202](reports/BUG-0202.md) | A page limit of 0 or less still yields a page, then says it stopped after 0 pages | bug | low | Found by the refactoring review of 2026-12-25, as B6. |
| [BUG-0203](reports/BUG-0203.md) | `type_argument` leaves a model named as text inside another type, as in `list["Card"]`, unresolved | bug | low | Found by the refactoring review of 2026-12-25, as B7. |
| [BUG-0204](reports/BUG-0204.md) | A `RuntimeError` from a Pydantic model's own code escapes `PydanticAdapter.encode` raw | bug | low | Found by the refactoring review of 2026-12-25, as B8. |
| [BUG-0205](reports/BUG-0205.md) | `type_argument` drops the metadata of a target written as text, as in `"Annotated[User, ...]"` | bug | low | The fix is in the working tree, not committed. Found by the refactoring review of 2026-12-25, as the |
| [BUG-0206](reports/BUG-0206.md) | A `RuntimeError` from a model's own code while decoding escapes every adapter raw | bug | low | Found on 2026-12-26 while reproducing BUG-0204. |
| [BUG-0207](reports/BUG-0207.md) | A response that trickles in outlasts the call's deadline, and the call succeeds | bug | low | Found by the adoption review `local/endpoint/adoptions/01-corvid-freight.md`, Improvement 1, and lis |
| [BUG-0208](reports/BUG-0208.md) | A list or dataclass under `Any` is said not to fit it, so a generic union member can be named wrongly | bug | low | Found by the refactoring review of 2026-12-26. |
| [BUG-0209](reports/BUG-0209.md) | The `repr` of a client whose settings were refused raises `AttributeError` | bug | low | Found by the refactoring review of 2026-12-26. |
| [CONTRACT-0081](reports/CONTRACT-0081.md) | With `PydanticAdapter` or `MsgspecAdapter`, a standard `Reference[Species]` forgets what it leads to | contract | low | Found while checking BUG-0135. Base 52ba996 does the same. BUG-0135 at 037555d brings it to `StdlibA |
| [CONTRACT-0082](reports/CONTRACT-0082.md) | A transport takes `inf`, NaN or a negative timeout, and the blocking one then fails with a raw error | contract | low |  |
| [CONTRACT-0083](reports/CONTRACT-0083.md) | Python 3.12 fails with a raw `AttributeError` for an operation or mount on a builtin | contract | low | Found while fixing CONTRACT-0070, whose files do not include hints.py |
| [CONTRACT-0084](reports/CONTRACT-0084.md) | `type_argument` returns a type that still names an unfilled `*Ts` | contract | low | Found while fixing CONTRACT-0068, which covers a `*Ts` that is the argument itself and not one insid |
| [CONTRACT-0085](reports/CONTRACT-0085.md) | A mount on an operation or a property fails with a raw `AttributeError` or `TypeError` | contract | low | Found while checking CONTRACT-0070, which gave the operation a stricter test than the mount |
| [CONTRACT-0086](reports/CONTRACT-0086.md) | `type_argument` refuses `Row[*tuple[int]]`, which names exactly one type | contract | low | Found while checking CONTRACT-0068. Before it, the answer was `*tuple[int]`, which decodes a list an |
| [CONTRACT-0087](reports/CONTRACT-0087.md) | A client cannot undo an inherited `ERRORS` entry with `None`, though a component and an operation can | contract | low | Found by the refactoring review of 2026-12-25, as B4. |
| [CONTRACT-0088](reports/CONTRACT-0088.md) | No client hook reports a request that got no response, such as a timeout | contract | low | Found by the adoption review `local/endpoint/adoptions/01-corvid-freight.md`, Improvement 2, and lis |
| [RESOURCE-0001](reports/RESOURCE-0001.md) | A blocking client that refuses an awaited `refresh` or `before_send` leaves its HTTPX client open | resource | low | The fix is in the working tree, not committed. Found by the refactoring review of 2026-12-25, as B2. |
| [SECURITY-0012](reports/SECURITY-0012.md) | A value filled into the end of a host name can send the request to another host | security | low |  |
| [TEST-0115](reports/TEST-0115.md) | Three adapter tests fail on Pydantic 2.7 to 2.13, which the compatibility page supports | test | low | Found while checking ep17/adapters; the same at base 52ba996. Not run on 2.6, 2.8 or 2.9 |
| [TEST-0116](reports/TEST-0116.md) | Endpoint's tests cannot start where `pytest-asyncio` is installed | test | low | Found on 2026-12-26 while installing httpx2 in the workspace's environment. |
| [TEST-0117](reports/TEST-0117.md) | A test of spread bytes fails at random on Python 3.14 under coverage | test | low | Found by the refactoring review of 2026-12-26. |
| [TEST-0118](reports/TEST-0118.md) | The Pydantic alias key test fails on the oldest supported Pydantic | test | low |  |
| [TYPING-0002](reports/TYPING-0002.md) | Type checkers reject `ERRORS = {404: None}`, which components and operations accept | typing | low | Found by the refactoring review of 2026-12-25, as B3. |
| [TYPING-0003](reports/TYPING-0003.md) | Type checkers reject `None` in `CODECS`, which switches a built-in codec off | typing | low | Found by the refactoring review of 2026-12-25, as B5. |
| [TYPING-0004](reports/TYPING-0004.md) | Type checkers reject `HTTPXTransport(timeout=httpx2.Timeout(...))`, which works | typing | low | Found by the refactoring review of 2026-12-25, as B9. |
| [TYPING-0005](reports/TYPING-0005.md) | `Request.params` is typed as text alone, though a value may be `bytes` | typing | low | The fix is in the working tree, not committed. Found by the refactoring review of 2026-12-25, in its |
| [TYPING-0006](reports/TYPING-0006.md) | `from_manifest` is typed as a base class that a client's `transport=` refuses | typing | low | The fix is in the working tree, not committed. Found by the refactoring review of 2026-12-25. |

## Open

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [PERFORMANCE-0007](reports/PERFORMANCE-0007.md) | Every cached GET parses JSON and decodes Base64 for the entire stored body | performance | low | Candidate 1555bd3 on branch endpoint-performance, needs an independent check before fixed. |
| [PERFORMANCE-0008](reports/PERFORMANCE-0008.md) | RequestOptions walks every string parameter as a possible nested iterator | performance | low | Candidate 1363f0a on branch endpoint-performance, needs an independent check before fixed. |
| [PERFORMANCE-0009](reports/PERFORMANCE-0009.md) | PathTemplate.parse scans the full placeholder list for every name | performance | low | Candidate 198816a on branch endpoint-performance, needs an independent check before fixed. |
| [PERFORMANCE-0010](reports/PERFORMANCE-0010.md) | StdlibAdapter walks every item even when the response needs only a shallow copy | performance | low | Candidate 64145bb on branch endpoint-performance, needs an independent check before fixed. |
| [PERFORMANCE-0012](reports/PERFORMANCE-0012.md) | Reading streamed lines builds temporary lists even when a chunk completes no line | performance | low | Candidate d4960aa on branch endpoint-performance, needs an independent check before fixed. |
| [PERFORMANCE-0013](reports/PERFORMANCE-0013.md) | Request construction rebuilds headers for empty overrides and looks up multipart metadata on GET | performance | low | Candidate b7373a9 on branch endpoint-performance, needs an independent check before fixed. |
| [PERFORMANCE-0014](reports/PERFORMANCE-0014.md) | AdapterRegistry repeats model library detection for every object of the same class | performance | low | Candidate 97cad22 on branch endpoint-performance, needs an independent check before fixed. |
| [PERFORMANCE-0015](reports/PERFORMANCE-0015.md) | Binding wide operations scans every accepted name for each keyword | performance | low | Candidate 4847a37 on branch endpoint-performance, needs an independent check before fixed. |
| [PERFORMANCE-0016](reports/PERFORMANCE-0016.md) | CSV encoding sends every plain string cell through scalar conversion | performance | low | Candidate 9a0df5e on branch endpoint-performance, needs an independent check before fixed. |
| [PERFORMANCE-0017](reports/PERFORMANCE-0017.md) | StdlibAdapter resolves the same dataclass and field types for every row in a list | performance | low | Candidate 890c156 on branch endpoint-performance, needs an independent check before fixed. |
| [PERFORMANCE-0018](reports/PERFORMANCE-0018.md) | A literal request path is parsed and rendered as a template on each call | performance | low | Candidate eb73933 on branch endpoint-performance, needs an independent check before fixed. |

## Blocked

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [CONTRACT-0009](reports/CONTRACT-0009.md) | A class's own parameter defaults are ignored | contract | low | Failed twice and was reverted. Structs, slots and frozen dataclasses, and dataclasses decoded by Pyd |

## Deferred

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [BUG-0170](reports/BUG-0170.md) | A relative next link that points at itself is followed for 1,000 requests | bug | low | Legacy declined. Not a bug. RFC 3986 resolves the link this way, each address is new, and the guide' |
