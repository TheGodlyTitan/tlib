# operations.base
Verdict: minor changes
Verified: 2026-12-23, 4 confirmed, 1 revised, 0 rejected

## operations.base-01: A lower-case method on a declared operation is never cached or redirected
- Verdict:   confirmed -- prints `get` on 3.12 and 3.14; fix alone passes suite, ruff, mypy; covers messages.method-E1
- Final severity: low
- Where:     `BaseOperation.__init__`, line 89
- Type:      bug
- Severity:  low
- Problem:   From messages.method-E1. `operation("get", ...)` keeps `"get"`. `client.request` upper-cases its method, but the cache (`engine/exchange.py`) and redirects (`engine/hops.py`) compare with `OpMethod.GET` exactly. No example writes a lower-case method.
- Evidence:  With `SETUP` of operations.arguments-01: `api.n.low(); print(t.last.method)` prints `get`. messages.method-E1 holds a script showing the skipped cache and the 302 raised as `HTTPStatusError`.
- Fix:       

```python
self.method     = str(method).upper()
```

- Trade-off: Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. A declared method is now upper case in `repr`, `list_operations` and the request. A method that is case-sensitive on purpose would change; httpx2 already upper-cases it on the wire.
- Test:      Declare `operation("get", "/l")`, call it, assert `t.last.method == "GET"`.

## operations.base-02: `errors=` on an operation is not checked
- Verdict:   revised -- real on 3.12 and 3.14, but the fix must import from `errors`, not export from `clients`
- Final severity: low
- Correction: With components.base-01 (which moves `check_errors` to `errors/rules.py` and exports it from `endpoint.errors`), only add `check_errors` to the `from endpoint.errors import (...)` block of operations/base.py and call `check_errors(self.errors)` after `self.errors = dict(errors)`. Nothing is exported from `endpoint.clients`. In clients/base.py the runtime line becomes `from endpoint.errors import check_errors, ConfigurationError`. Both together: no import cycle (each of errors, components, clients, operations, endpoint imports first), test_layers 159 passed, suite, ruff, mypy pass.
- Where:     `BaseOperation.__init__`, line 95
- Type:      bug
- Severity:  low
- Problem:   From errors.rules-E1, the `errors=` half. A client's `ERRORS` is checked (I-015); the same map on an operation is accepted. A text key never matches, so the SDK's exception is silently not raised. A value that is not callable raises a bare `TypeError` at the first matching response. Low: mypy rejects the text key, and no example does it. The `ERRORS` attribute of a component belongs to components.base and is not fixed by this.
- Evidence:  With `SETUP` of operations.arguments-01, `errors={"404": KeyError}` is accepted at class definition and `api.n.e()` sends the request. errors.rules-E1 has the 404 and `TypeError` output.
- Fix:       Export `check_errors` from `endpoint.clients` (`from .checks import check_errors`, and add it to `__all__`), then:

```python
from endpoint.clients import BaseClient, check_errors
...
        self.errors     = dict(errors)
        check_errors(self.errors)
```

- Trade-off: Tested alone: 1603 passed, 1 skipped; ruff and mypy pass (layer and public interface tests included). A bad map now raises `ConfigurationError` when the class is defined, so an SDK with a dead entry stops importing. The message says `ERRORS`, not `errors=`.
- Test:      `pytest.raises(ConfigurationError)` around a class body declaring `errors={"404": KeyError}`.

## operations.base-03: A walk sends an iterator header with the first page only
- Verdict:   confirmed -- second page sends `''` on 3.12 and 3.14; with the fix both send `a,b`; suite, ruff, mypy pass
- Final severity: low
- Where:     `page_calls`, lines 332-335
- Type:      bug
- Severity:  low
- Problem:   The comment says every page is sent these, so an iterator is read once and kept, but only query arguments are kept. A header with an encoder that takes an iterable is sent empty from the second page on, with no error. No example passes an iterator to a header.
- Evidence:  With `SETUP` of operations.arguments-01, same on 3.14:

```python
list(api.n.h.pages(fields=(x for x in ["a", "b"])))
print([c.headers.get("fields") for c in t.calls])   # ['a,b', '']
```

- Fix:       

```python
for spec in (*binding.query, *binding.headers):
```

- Trade-off: Tested alone: 1603 passed, 1 skipped; ruff and mypy pass; output becomes `['a,b', 'a,b']`. In a walk, a header encoder now receives a list in place of the iterator. A single call is unchanged. Path arguments are left: a bound one is not in `sent`.
- Test:      The script above, asserting both pages send `a,b`.

## operations.base-04: Nothing in `tests` checks `auth=` on an operation
- Verdict:   confirmed -- the mutant passes `tests`; the proposed test passes unchanged and fails under it
- Final severity: low
- Where:     `plan_for`, line 275
- Type:      test
- Severity:  low
- Problem:   If `auth=False` were ignored, the client's credential would go to an operation declared public, and `tests` would pass. Only `examples/minecraft` tests notice (3 fail), and `tests` is meant to prove the package without the examples.
- Evidence:  Mutation row 24 survives `tests`. The test below passes unchanged and fails under it.
- Fix:       Add to `tests`:

```python
def test_an_operation_may_send_no_credentials():
    class Items(Namespace):
        @operation.get("/open", auth=False)
        def public(self) -> None: ...

    class Api(Client):
        HOST = "https://api.test"

        @namespace()
        def items(self) -> Items: ...

    t = MockTransport(fallback=lambda r: Response(204, {}, b"", r))
    Api(transport=t, auth=BearerAuth("secret")).items.public()
    assert "authorization" not in {name.lower() for name in t.last.headers}
```

- Trade-off: None: a test only; checked it passes with no source change.
- Test:      The test above.

## operations.base-05: Nothing tests that two components at one path keep their own plan
- Verdict:   confirmed -- the mutant passes `tests`; the proposed test passes unchanged and fails under it
- Final severity: low
- Where:     `call_key`, line 224
- Type:      test
- Severity:  low
- Problem:   Without `lineage` in the key, two subclasses of a component mounted at one path share the first plan built, so one raises the other's errors and could decode into the other's `MODEL`. `tests` would pass.
- Evidence:  Mutation row 18 survives. The test below passes unchanged and fails under it.
- Fix:       Add to `tests`:

```python
def test_one_path_under_two_components_keeps_two_plans():
    class Missing(NotFoundError): ...

    class Items(Namespace):
        PATH = "/i"

        @operation.get("/")
        def shared(self) -> None: ...

    class Strict(Items):
        ERRORS = {404: Missing}

    class Api(Client):
        HOST = "https://api.test"

        @namespace()
        def items(self) -> Items: ...

        @namespace(path="/i")
        def strict(self) -> Strict: ...

    api = Api(transport=MockTransport(
        fallback=lambda r: Response(404, {}, b"", r)))
    with pytest.raises(NotFoundError) as first:
        api.items.shared()
    with pytest.raises(Missing):
        api.strict.shared()
    assert first.type is NotFoundError
```

- Trade-off: None: a test only; checked it passes with no source change.
- Test:      The test above.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 113 | No `unwrap` without `response` check | `tests` (all) | caught |  |
| 2 | 113 | `unwrap` with a stream allowed | `tests` (all) | caught |  |
| 3 | 128 | Operation on a client allowed | `tests` (all) | caught |  |
| 4 | 130 | Reserved names allowed | `tests` (all) | caught |  |
| 5 | 156 | `response=` ignored | `tests` (all) | caught |  |
| 6 | 161 | Unresolved return not refused | `tests` (all) | caught |  |
| 7 | 179 | Type parameters not filled | `tests` (all) | caught |  |
| 8 | 181 | Open type parameter allowed | `tests` (all) | caught |  |
| 9 | 200 | Unlisted format allowed | `tests` (all) | caught |  |
| 10 | 208 | Format keeps `unwrap` | `tests` (all) | caught |  |
| 11 | 209 | Format keeps `next_page` | `tests` (all) | caught |  |
| 12 | 210 | Format keeps `formats` | `tests` (all) | survived | A format copy's `formats` is read only by a second `.using`, which the types do not offer |
| 13 | 211 | `label` ignored | `tests` (all) | caught |  |
| 14 | 213 | Format sends no own `Accept` | `tests` (all) | caught |  |
| 15 | 205 | Format copy not cached on read | `tests` (all) | survived | Same result: `setdefault` still returns the first copy, only an unused copy is made. The first run failed once in `test_properties` (not this module); a full rerun passed |
| 16 | 215 | `setdefault` replaced by assignment | `tests` (all) | survived | Differs only when two threads build the same copy at once |
| 17 | 224 | Plan key without prefix | `tests` (all) | caught |  |
| 18 | 224 | Plan key without lineage | `tests` (all) | survived | operations.base-05 |
| 19 | 246 | Plan not cached | `tests` (all) | survived | Only speed changes; the plan built again is equal |
| 20 | 251 | No `MODEL` fallback | `tests` (all) | caught |  |
| 21 | 259 | Bad `Result` not refused at plan time | `tests` (all) | caught |  |
| 22 | 263 | Other mode's stream allowed | `tests` (all) | caught |  |
| 23 | 273 | Operation `errors=` dropped | `tests` (all) | caught |  |
| 24 | 275 | Operation `auth=` ignored | `tests` (all) | survived | operations.base-04. `examples/minecraft` tests catch it, `tests/` does not |
| 25 | 305 | Call not recorded | `tests` (all) | caught |  |
| 26 | 324 | No refusal without `next_page` | `tests` (all) | caught |  |
| 27 | 335 | Iterator not kept | `tests` (all) | caught |  |
| 28 | 340 | First page not guarded | `tests` (all) | caught |  |
| 29 | 344 | Empty URL does not end walk | `tests` (all) | caught |  |
| 30 | 357 | Idempotency key not renewed | `tests` (all) | caught |  |
| 31 | 349 | Bad URL not wrapped | `tests` (all) | caught |  |
| 32 | 358 | Later pages not guarded | `tests` (all) | caught |  |
| 33 | 339 | `page_limit` ignored | `tests` (all) | caught |  |
| 34 | 355 | Earlier arguments dropped | `tests` (all) | caught |  |
| 35 | 377 | Endpoint error from `next_page` rewrapped | `tests` (all) | caught |  |
| 36 | 384 | `next_page` return type not checked | `tests` (all) | caught |  |
| 37 | 380 | `next_page` errors not wrapped | `tests` (all) | caught |  |
| 38 | 400 | `unwrap` called for empty body | `tests` (all) | caught |  |
| 39 | 403 | Endpoint error from `unwrap` rewrapped | `tests` (all) | caught |  |
| 40 | 407 | `unwrap` errors not wrapped | `tests` (all) | caught |  |
| 41 | 241 | Client mixin not refused | `tests` (all) | caught |  |
| 42 | 109 | `__doc__` not copied | `tests` (all) | survived | Cosmetic: read only by `help()` on the class attribute. A bound call copies these from `fn` |
| 43 | 110 | `__name__` not copied | `tests` (all) | survived | As row 42. `__set_name__` sets the name used in messages |
| 44 | 111 | `__qualname__` not copied | `tests` (all) | survived | As row 42 |
| 45 | 413 | `__repr__` changed | `tests` (all) | caught |  |

Each run used `-x` on the whole `tests` folder. The unmutated copy passed: 1603 passed, 1 skipped.

## Considered and kept
- auth.none-E1 (a non-bool `auth=` counts as true): not made a finding. `auth` is typed `bool | None`, and `mypy --strict` rejects `@operation.get("/a", auth="yes")` with `[arg-type]`. The one text that invited `auth=NoAuth()` is fixed by auth.none-01.
- A relative next URL is resolved against the first page's URL, not the page it came from. `url_call` and `docs/guides/pagination.md` say so.
- `in_format` copies share `others`; a copy has no `formats`, so it never writes there.
- `page_calls` does not keep a body iterator: the JSON encoder refuses a generator with `RequestEncodingError`.
- `DefinitionError` for `unwrap=` with a stream or no `response=` is raised at decoration time, and tested.

## Unproven
None.
