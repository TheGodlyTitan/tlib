# Module: clients.async_client

- Stage: verified
- File: endpoint/src/endpoint/clients/async_client.py

## clients.async_client-01: Nothing tests the client's error map on awaited `request` and `follow`

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/clients/async_client.py:132`, `endpoint/src/endpoint/clients/async_client.py:165`. `request` line 132; `follow` line 165
- Files: `endpoint/tests/test_client.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Both can pass `{}` instead of `runtime.errors` with the suite passing. A client's `ERRORS` would then be ignored on these calls. The blocking client's copies are tested.

### Evidence

Mutations 56 and 57.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 56 | 165 | `follow` drops the error map | tests | survived | clients.async_client-01 |
| 57 | 132 | `request` drops the error map | tests | survived | clients.async_client-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/clients/async_client.py:131-133`:

```python
        )
        reply = await run_async(runtime, call)
        return decode_result(runtime, reply, response, runtime.errors)
```

`endpoint/src/endpoint/clients/async_client.py:164-166`:

```python
        reply   = await run_async(runtime, call)
        return decode_result(runtime, reply, response, runtime.errors)

```

### Context

- **Callers:** `AsyncClient` is used at `endpoint/src/endpoint/mounts/mount.py:213`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_httpx_mock.py`, `endpoint/tests/test_client.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_binding.py`.

### Fix

Add:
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

**Trade-offs and behavior changes:**

None. A test only; passes on the unchanged source.

### Test

The test above; it fails on both mutations.

The hunt named no test file. `endpoint/tests/test_client.py` is where tests of this code are now.

### Verified

confirmed -- mutations 56 and 57; mutation rerun: the full `tests` folder misses it, the proposed test catches it and passes on the unchanged source

## Considered

- A blocking cache is accepted and runs on the event loop. That is I-046, documented.
- `close` cancelled midway leaves `closed` set and is not retried, the same promise as the blocking client.
- No `check_cache` override: an awaited client can use either kind of cache.

Every mutation tried is in `../original/modules/clients.async_client.md`.

## Minor

- none

## Unproven

- none
