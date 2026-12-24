# Module: engine.drivers

- Stage: verified
- File: endpoint/src/endpoint/engine/drivers.py

## engine.drivers-01: Nothing checks that a blocking client closes the engine when a step is interrupted

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/engine/drivers.py:58`. `run_sync`, line 58 (`steps.close()`)
- Files: `endpoint/tests/test_renewal.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

A `KeyboardInterrupt` inside `refresh` leaves the engine suspended while it holds the renewal lock. Without `steps.close()` the lock stays held for as long as the traceback lives, and the next call hangs. The awaited twin is covered by the cancellation test; the blocking one is not.

### Evidence

Replacing `steps.close()` with `pass` in `run_sync` passes all 1603 tests. The same change in `run_async` hangs the suite.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 5 | 43 | `run_sync` does not close the engine | tests (all) | survived | drivers-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/engine/drivers.py:57-59`:

```python
    steps = exchange(runtime, call, asyncio.sleep)
    value = None
    try:
```

### Context

- **Callers:** `run_sync` is used at `endpoint/src/endpoint/clients/client.py:155`, `endpoint/src/endpoint/clients/client.py:187`, `endpoint/src/endpoint/components/component.py:94`, `endpoint/src/endpoint/operations/blocking.py:59`. Found by searching for the name.
- **Related findings:** engine.renewal-01.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Run the call on a daemon thread, so a stuck one does not hold up the exit. With this form the mutant gives one ordinary failure after five seconds:
```python
def finishes(call):
    """Return whether `call` ends in time, on a thread that may be left."""
    thread = Thread(target=call, daemon=True)
    thread.start()
    thread.join(5)
    return not thread.is_alive()
```
The end of the test is then `assert finishes(lambda: library.books.get(1))` and `assert caught.type is KeyboardInterrupt`. engine.renewal-01 uses the same helper. Passes on the snapshot on 3.12 and 3.14.

**First proposal:**

(`Token`, `OK` from `tests/test_renewal.py`; `EXPIRED = Route("GET", "/books/1", 401)`.)
```python
def test_an_interrupted_renewal_releases_the_lock():
    class Interrupted(Token):
        def refresh(self, response):
            if not self.refused:
                self.refused.append(response)
                raise KeyboardInterrupt
            return super().refresh(response)

    library = BLOCKING.library(
        BLOCKING.mock(EXPIRED, EXPIRED, OK), {"auth": Interrupted()},
    )
    # `caught` keeps the traceback alive.
    with pytest.raises(KeyboardInterrupt) as caught:
        library.books.get(1)
    pool = ThreadPoolExecutor(1)
    assert pool.submit(library.books.get, 1).result(timeout=5).id == 1
    assert caught.type is KeyboardInterrupt
    pool.shutdown()
```
Passes on the snapshot; hangs or fails on the mutant.

**Trade-offs and behavior changes:**

On a regression the test run does not exit, because the stuck thread is joined at exit. A new test only.

### Test

The one above.

### Verified

revised -- the mutant passes the full suite on 3.14 and the test finds it, but then the test run itself never ends

## Considered

- The two drivers repeat each other. Merging them needs one of them to fake the other's `await`.
- Cancelling while a rejected stream is being read leaves `value` as the coroutine, so the driver closes nothing. `AsyncStream.__aiter__` closes it: a script cancelling there saw the body closed.

Every mutation tried is in `../original/modules/engine.drivers.md`.

## Minor

- none

## Unproven

- none
