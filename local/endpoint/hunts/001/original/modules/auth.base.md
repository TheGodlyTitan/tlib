# auth.base
Verdict: sound
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## Elsewhere
### auth.base-E1: An `apply` that is async or returns nothing fails with a raw `AttributeError`
- Verdict:   confirmed -- `AttributeError: 'coroutine' object has no attribute 'url'`; settled by clients.checks-01 for the async half
- Final severity: low
- Correction: With the clients.checks-01 change an async `apply` raises `ConfigurationError` when the client is made. An `apply` that forgets `return` still gives the raw `AttributeError`. Leave that: it cannot be seen before a call, and a type checker rejects it.
- Owner: clients.checks-01
- Module:    clients.checks (`check_auth`)
- Severity:  low
- Problem:   `check_auth` only asks that `apply` is callable. An `async def apply` passes, and so does one that forgets `return`. The first call then fails with an error that does not name the auth object. `refresh` may be async, so an `AsyncClient` user may expect `apply` to be too. Nothing is sent, and a type checker rejects both.
- Evidence:
  ```python
  class AsyncApply:
      async def apply(self, request): return request
  Client(host="https://h.test", auth=AsyncApply(), transport=MockTransport(routes=[Route("GET", "/x", 200, {})])).request("GET", "/x", dict)
  ```
  Output, both modes: `AttributeError: 'coroutine' object has no attribute 'url'` and `RuntimeWarning: coroutine 'AsyncApply.apply' was never awaited`. With a cache: `... has no attribute 'params'`. A forgotten `return` gives `'NoneType' object has no attribute 'url'`. A possible fix is to refuse `iscoroutinefunction(auth.apply)` in `check_auth`; not tested.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 9 | Module raises on import (setup check) | related | caught | |
| 2 | 13 | Not `runtime_checkable` | tests | survived | No code in the package or examples calls `isinstance(x, Auth)` |
| 3 | 21 | `apply` renamed | related | caught | |
| 4 | 21 | Parameter `request` renamed | related | caught | |
| 5 | 21 | Return type `object` | related | caught | |
| 6 | 23 | Default body returns the request | tests | survived | Only a subclass with no `apply` of its own would see it; none exists |

"Related" is test_core, test_client, test_security, test_renewal, test_reliability, test_execution and test_public_interface.

## Considered and kept
- `Auth` is a `Protocol`, so a subclass that misspells `apply` inherits an empty body that returns `None`. The docstring says no inheritance is needed, and no code subclasses it.
- pyright rejects `def apply(self, req)` because the parameter name differs, though the engine passes it by position. The guide shows `request`, and this is normal for a protocol.

## Unproven
None.
