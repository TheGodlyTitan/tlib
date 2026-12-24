# auth.renewable
Verdict: sound
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## Elsewhere
### auth.renewable-E1: A blocking client accepts an async `refresh` and fails at the first 401
- Verdict:   confirmed -- the client is built and the first 401 raises; settled by clients.checks-01
- Final severity: low
- Correction: With the clients.checks-01 change it raises `ConfigurationError` when the client is made. engine.renewal-E1 changes only the last sentence of the `refresh` docstring in this module. No finding here touches that text, and it agrees with clients.checks-01, so there is no conflict.
- Owner: clients.checks-01
- Module:    clients.client (or clients.checks)
- Severity:  low
- Problem:   An async cache is refused when a blocking client is built. An async `refresh` is not. The mistake shows only when a token first expires, which may be in production.
- Evidence:
  ```python
  class AsyncRefresh:
      def apply(self, request): return request
      async def refresh(self, response): return True

  c = Client(host="https://h.test", auth=AsyncRefresh(), transport=MockTransport(routes=[Route("GET", "/x", 401)]))
  print("client built")
  c.request("GET", "/x", dict)
  ```
  Output: `client built`, then `ConfigurationError: AsyncRefresh.refresh() is a coroutine function, which a blocking client cannot await`. `Client.check_cache` in `clients/client.py` makes the same check early for `cache.get`. An early check would change `test_a_blocking_client_refuses_an_awaited_renewal`, which builds the client outside `pytest.raises`. Not tested.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 16 | Not `runtime_checkable` | tests | survived | `Auth` passes the runtime flag down, so `isinstance` still works |
| 2 | 17 | `Auth` base removed | related | caught | |
| 3 | 37 | `refresh` renamed | test_renewal | caught | |
| 4 | 37 | Return type `bool` only | related | caught | |

"Related" is test_core, test_client, test_security, test_renewal, test_reliability, test_execution and test_public_interface.

## Considered and kept
- Any auth object with a `refresh` attribute counts as renewable, whatever its signature. The guide says to add `refresh` for this, and a runtime protocol cannot check signatures.
- "One client runs it once at a time" is exact: two clients sharing one auth object each renew on their own.
- The docstring does not list the cases that skip renewal (an open file, another origin). The guide does.

## Unproven
None.
