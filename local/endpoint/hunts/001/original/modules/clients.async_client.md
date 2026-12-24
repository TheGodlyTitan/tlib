# clients.async_client
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## clients.async_client-01: Nothing tests the client's error map on awaited `request` and `follow`
- Verdict:   confirmed -- mutations 56 and 57; mutation rerun: the full `tests` folder misses it, the proposed test catches it and passes on the unchanged source
- Final severity: low
- Where:     `request` line 132; `follow` line 165
- Type:      test
- Severity:  low
- Problem:   Both can pass `{}` instead of `runtime.errors` with the suite passing. A client's `ERRORS` would then be ignored on these calls. The blocking client's copies are tested.
- Evidence:  Mutations 56 and 57.
- Fix:       Add:
  ```python
  class Missing(NotFoundError): ...

  @pytest.mark.parametrize("call", [
      lambda library: library.request("GET", "/x", dict),
      lambda library: library.follow(f"{HOST}/x", dict),
  ])
  def test_an_undeclared_call_reads_the_clients_error_map(mode, call):
      library = mode.library(
          mode.mock(Route("GET", "/x", 404)), ERRORS={404: Missing},
      )
      with pytest.raises(Missing):
          mode.run(lambda: call(library))
  ```
- Trade-off: None. A test only; passes on the unchanged source.
- Test:      The test above; it fails on both mutations.

## Elsewhere
None.

## Mutations
Unmutated copy: 1603 passed, 1 skipped. Each row ran the full `tests` folder with `-x`.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 52 | 57 | `close` not idempotent | tests | caught | |
| 53 | 60 | transport left open | tests | caught | |
| 54 | 59 | not marked closed | tests | caught | |
| 55 | 176 | `__aexit__` does not close | tests | caught | |
| 56 | 165 | `follow` drops the error map | tests | survived | clients.async_client-01 |
| 57 | 132 | `request` drops the error map | tests | survived | clients.async_client-01 |
| 58 | 129 | `request` drops `params` | tests | caught | |
| 59 | 129 | `request` drops `headers` | tests | caught | |
| 60 | 130 | `request` drops `options` | tests | caught | |

## Considered and kept
- A blocking cache is accepted and runs on the event loop. That is I-046, documented.
- `close` cancelled midway leaves `closed` set and is not retried, the same promise as the blocking client.
- No `check_cache` override: an awaited client can use either kind of cache.

## Unproven
None.
