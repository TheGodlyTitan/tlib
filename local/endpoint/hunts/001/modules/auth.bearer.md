# Module: auth.bearer

- Stage: verified
- File: endpoint/src/endpoint/auth/bearer.py

## auth.bearer-01: Nothing tests a custom scheme

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/auth/bearer.py:36-38`. `BearerAuth.apply`, lines 36-38
- Files: `endpoint/tests/test_security.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`scheme` is public and documented for APIs that use another word. Ignoring it would pass the suite.

### Evidence

Mutation 3 below survives the full `tests` folder. No test or example passes `scheme=`.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 3 | 37 | `scheme` ignored | tests | survived | auth.bearer-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/auth/bearer.py:35-39`:

```python
        """Return `request` with its authorization header set."""
        return request.with_headers({
            "Authorization": f"{self.scheme} {self.token}",
        })

```

### Context

- **Callers:** `BearerAuth` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_execution.py`, `endpoint/tests/test_security.py`, `endpoint/tests/test_client.py`, `endpoint/tests/test_core.py`.

### Fix

```python
def test_bearer_auth_sends_the_scheme_it_was_given():
    request = Request("GET", "https://x.test/")
    applied = BearerAuth("t", scheme="token").apply(request)
    assert applied.headers["Authorization"] == "token t"
```
It passes on the module and fails under the mutation.

**Trade-offs and behavior changes:**

None. A new test only.

### Test

This is the test.

The hunt named no test file. `endpoint/tests/test_security.py` is where tests of this code are now.

### Verified

confirmed -- mutation rerun: the full `tests` folder still passes, and the proposed test fails on it

## Considered

- A token that is not text is sent as its text form: see auth.basic-01.
- The missing `Raises` section: see auth.api_key-02.
- A token holding a newline is not checked here. It fails when sent, and the error does not show the value (authentication guide).

Every mutation tried is in `../original/modules/auth.bearer.md`.

## Minor

- none

## Unproven

- none
