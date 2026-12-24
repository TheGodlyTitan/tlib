# testing.route
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## testing.route-01: Nothing checks that a route's own content type wins
- Verdict:   confirmed -- the mutation passes the full suite and fails the proposed test
- Final severity: low
- Where:     `Route.json`, line 61
- Type:      test
- Severity:  low
- Problem:   `headers={"content-type": "application/problem+json"}` could be silently replaced by `application/json`, and error tests would decode another way than production.
- Evidence:  Mutation 4 below survives the full `tests` folder.
- Fix:       Add the test. It fails for the mutant and passes on the source.

```python
def test_a_routes_own_content_type_wins():
    route = Route.json(
        "GET", "/x", {}, headers={"content-type": "application/problem+json"},
    )
    assert route.headers["content-type"] == "application/problem+json"
```
- Trade-off: None: a test only; ran it on the unchanged source.
- Test:      The one above.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 42 | `(self.host or "").lower().rstrip("/")` to `(self.host or "").rstrip("/")` | related | caught |  |
| 2 | 42 | `(self.host or "").lower().rstrip("/")` to `(self.host or "").lower()` | related | caught |  |
| 3 | 43 | `self.method.upper(), f` to `self.method, f` | related | caught |  |
| 4 | 61 | `{"content-type": "application/json", **(headers or {})}` to `{**(headers or {}), "content-type": "application/json"}` | related, then full `tests` | survived | testing.route-01 |
| 5 | 59 | `status = status,` to `status = 200,` | related | caught |  |

The unmutated copy passed. `related` is test_testing, test_inventory, test_execution, test_client, test_declarations and examples/minecraft/tests.

## Considered and kept
- `key` lowercases the whole host string, so a `host` with a path in capitals never matches. The docstring says scheme and host only.
- `headers={"Content-Type": ...}` beside the default works: the later spelling wins when `Response` lowercases names.
- A route path holding a query never matches, and the error lists it.

## Unproven
None.
