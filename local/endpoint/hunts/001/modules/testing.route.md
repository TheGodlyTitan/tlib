# Module: testing.route

- Stage: verified
- File: endpoint/src/endpoint/testing/route.py

## testing.route-01: Nothing checks that a route's own content type wins

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/testing/route.py:61`. `Route.json`, line 61
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`headers={"content-type": "application/problem+json"}` could be silently replaced by `application/json`, and error tests would decode another way than production.

### Evidence

Mutation 4 below survives the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 4 | 61 | `{"content-type": "application/json", **(headers or {})}` to `{**(headers or {}), "content-type": "application/json"}` | related, then full `tests` | survived | testing.route-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/testing/route.py:60-62`:

```python
            content = json.dumps(body).encode("utf-8"),
            headers = {"content-type": "application/json", **(headers or {})},
            host    = host,
```

### Context

- **Callers:** `Route` is used at `endpoint/src/endpoint/testing/manifest.py:53`, `endpoint/src/endpoint/testing/manifest.py:72`, `endpoint/src/endpoint/testing/route.py:54`, `endpoint/src/endpoint/testing/router.py:52`, `endpoint/src/endpoint/testing/router.py:55`, `endpoint/src/endpoint/testing/router.py:65`, `endpoint/src/endpoint/testing/router.py:69`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_execution.py`, `endpoint/tests/test_reliability.py`, `endpoint/tests/test_client.py`, `endpoint/tests/test_renewal.py`.

### Fix

Add the test. It fails for the mutant and passes on the source.

```python
def test_a_routes_own_content_type_wins():
    route = Route.json(
        "GET", "/x", {}, headers={"content-type": "application/problem+json"},
    )
    assert route.headers["content-type"] == "application/problem+json"
```

**Trade-offs and behavior changes:**

None: a test only; ran it on the unchanged source.

### Test

The one above.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- the mutation passes the full suite and fails the proposed test

## Considered

- `key` lowercases the whole host string, so a `host` with a path in capitals never matches. The docstring says scheme and host only.
- `headers={"Content-Type": ...}` beside the default works: the later spelling wins when `Response` lowercases names.
- A route path holding a query never matches, and the error lists it.

Every mutation tried is in `../original/modules/testing.route.md`.

## Minor

- none

## Unproven

- none
