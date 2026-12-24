# Module: engine.renewal

- Stage: verified
- File: endpoint/src/endpoint/engine/renewal.py

## engine.renewal-01: Nothing checks renewal nested through a second client

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/engine/renewal.py:66`. `Renewal.renew`, line 66 (`(*renewing, self)`)
- Files: `endpoint/tests/test_renewal.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

If client A's `refresh` calls client B, and B's calls A, keeping the outer entries is what stops A waiting for itself. It can be lost with no test failing, and the result is a hang.

### Evidence

Mutation `RENEWING.set((self,))` passes all 1603 tests.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 8 | 66 | forget outer renewals | tests (all) | survived | renewal-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/engine/renewal.py:65-67`:

```python
        yield self.lock.acquire
        token = RENEWING.set((*renewing, self))
        try:
```

### Context

- **Callers:** `Renewal` is used at `endpoint/src/endpoint/clients/base.py:188`, `endpoint/src/endpoint/engine/runtime.py:135`, `endpoint/src/endpoint/engine/runtime.py:136`. Found by searching for the name.
- **Related findings:** engine.drivers-01.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Use the `finishes` helper of engine.drivers-01 instead of the pool. The mutant then gives one ordinary failure:
```python
def call():
    with pytest.raises(AuthenticationError):
        first.books.get(1)
assert finishes(call)
```
Passes on the snapshot on 3.12 and 3.14.

**First proposal:**

(`Token` from `tests/test_renewal.py`; `EXPIRED = Route("GET", "/books/1", 401)`.)
```python
def test_two_clients_renewing_through_each_other_do_not_hang():
    class Through(Token):
        def refresh(self, response):
            return self.other.request("GET", "/books/1", Response) is not None

    a, b = Through(), Through()
    first, second = (
        BLOCKING.library(BLOCKING.mock(routes=[EXPIRED]), {"auth": auth})
        for auth in (a, b)
    )
    a.other, b.other = second, first
    pool = ThreadPoolExecutor(1)
    with pytest.raises(AuthenticationError):
        pool.submit(first.books.get, 1).result(timeout=5)
    pool.shutdown(wait=False)
```
Passes on the snapshot; hangs on the mutant.

**Trade-offs and behavior changes:**

On a regression the test run does not exit, because the stuck thread is joined at exit. A new test only.

### Test

The one above.

### Verified

revised -- the mutant passes the full suite on 3.14 and the test finds it, but then the test run itself never ends

## Considered

- Cancellation while waiting for the lock or inside `refresh` releases the lock (`steps.close()` runs the `finally`; covered by the tasks test).
- When `refresh` returns False or raises, each waiting call runs it again, one at a time. A failure is not shared on purpose: the next try may work.
- `refresh` calling its own client from a new thread would hang, as a thread does not inherit `RENEWING`. The docstring covers calls `refresh` makes itself.
- A task started inside `refresh` inherits `RENEWING` and never renews. No such use exists.
- A blocking client only spots coroutines, not other awaitables. `refresh` with another awaitable in blocking code has no real case.
- `lock: Any` holds a `threading.Lock` or `asyncio.Lock`; the engine only yields its `acquire`. The wrong kind for a client is chosen nowhere (`clients/base.py` picks by mode).

Every mutation tried is in `../original/modules/engine.renewal.md`.

## Minor

- none

## Unproven

- none
