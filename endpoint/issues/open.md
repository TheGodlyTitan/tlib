# Open issues

Generated from reports. Closed issues: [closed.md](closed.md).

| Status | Count |
|---|---:|
| unverified | 5 |
| open | 0 |
| blocked | 0 |
| deferred | 1 |
| Total | 6 |

| Type | Serious | High | Medium | Low | Total |
|---|---:|---:|---:|---:|---:|
| bug | 0 | 0 | 0 | 3 | 3 |
| contract | 0 | 0 | 0 | 2 | 2 |
| security | 0 | 0 | 0 | 0 | 0 |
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
| [BUG-0210](reports/BUG-0210.md) | The converter renames your own `anext` method where two spaces follow `def` | bug | low | Found while fixing the open reports of 2026-12-26. Not caused by those fixes. |
| [BUG-0211](reports/BUG-0211.md) | `StdlibAdapter` accepts items for a `*Ts` alias named with no types | bug | low | Found while fixing the open reports of 2026-12-26. Not caused by those fixes. BUG-0193 fixed the sam |
| [CONTRACT-0089](reports/CONTRACT-0089.md) | `CODECS = {"application/atom+xml": None}` does not switch the XML codec off | contract | low | Found while fixing the open reports of 2026-12-26. Not caused by those fixes. TYPING-0003 documented |
| [CONTRACT-0090](reports/CONTRACT-0090.md) | `type_argument` returns `Callable[P, int]` with `P` unfilled, even where it was filled | contract | low | Found while fixing the open reports of 2026-12-26. Not caused by those fixes. CONTRACT-0084 fixed th |
| [TEST-0119](reports/TEST-0119.md) | The awaited trickling-headers test fails with httpx2 2.0.0, as it times making a client | test | low | Found while fixing the open reports of 2026-12-26. Not caused by those fixes. It failed in the basel |

## Open

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|

## Blocked

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|

## Deferred

| ID | Finding | Type | Severity | Note |
|---|---|---|---|---|
| [BUG-0170](reports/BUG-0170.md) | A relative next link that points at itself is followed for 1,000 requests | bug | low | Legacy declined. Not a bug. RFC 3986 resolves the link this way, each address is new, and the guide' |
