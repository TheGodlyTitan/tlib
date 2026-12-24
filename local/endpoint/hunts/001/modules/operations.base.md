# Module: operations.base

- Stage: verified
- File: endpoint/src/endpoint/operations/base.py

## operations.base-01: A lower-case method on a declared operation is never cached or redirected

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/operations/base.py:89`. `BaseOperation.__init__`, line 89
- Files: `endpoint/src/endpoint/operations/base.py`, `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

From messages.method-E1 (this fault). `operation("get", ...)` keeps `"get"`. `client.request` upper-cases its method, but the cache (`engine/exchange.py`) and redirects (`engine/hops.py`) compare with `OpMethod.GET` exactly. No example writes a lower-case method.

### Evidence

With `SETUP` of operations.arguments-01: `api.n.low(); print(t.last.method)` prints `get`. messages.method-E1 (this fault) holds a script showing the skipped cache and the 302 raised as `HTTPStatusError`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/operations/base.py:88-90`:

```python
    ) -> None:
        self.method     = str(method)
        self.declared   = PathTemplate.parse(path)
```

### Context

- **Callers:** `BaseOperation` is used at `endpoint/src/endpoint/operations/awaited.py:37`, `endpoint/src/endpoint/operations/blocking.py:37`, `endpoint/src/endpoint/operations/declared.py:27`, `endpoint/src/endpoint/testing/definitions.py:52`, `endpoint/src/endpoint/testing/inventory.py:83`. Found by searching for the name.
- **Same fault elsewhere:** also reported as messages.method-E1, below.
- **Related findings:** operations.arguments-01.

**messages.method-E1, seen from `messages.method`: A lower-case method on a declared operation is never cached or redirected**

`operation("get", ...)` keeps `"get"` as written (`self.method = str(method)`, operations/base.py:89). `client.request("get", ...)` upper-cases it (engine/requests.py:179), and `Request.is_idempotent` upper-cases too. But the cache (engine/exchange.py:57) and redirect following (engine/hops.py:153) compare with `OpMethod.GET` exactly. httpx2 sends `GET` on the wire, so the call looks right but skips the cache, and a 301, 302, 307 or 308 is raised as an error. Low: the `operation.get` shortcut and `OpMethod` give upper case, and no example writes a lower-case method.

Verdict: confirmed -- covered by operations.base-01

Script, run with `PYTHONPATH=snapshot/src` on 3.14:

    from endpoint import Client, Namespace, namespace, operation, HTTPXTransport
    import httpx2

    class Items(Namespace):
        PATH = "/items"
        @operation("GET", "/")
        def upper(self) -> dict: ...
        @operation("get", "/")
        def lower(self) -> dict: ...
        @operation("GET", "/old")
        def upper_moved(self) -> dict: ...
        @operation("get", "/old")
        def lower_moved(self) -> dict: ...

    class Api(Client):
        HOST = "https://x.test"
        MAX_REDIRECTS = 5
        @namespace()
        def items(self) -> Items: ...

    class Store(dict):
        def set(self, key, value, ttl=None): self[key] = value

    sent = []
    def handler(r):
        sent.append((r.method, "if-none-match" in r.headers))
        if r.url.path.endswith("/old"):
            return httpx2.Response(302, headers={"location": "/items"})
        return httpx2.Response(200, json={}, headers={"etag": '"v1"'})

    for name in ("upper", "lower"):
        store = Store()
        api = Api(transport=HTTPXTransport(client=httpx2.Client(transport=httpx2.MockTransport(handler))), cache=store)
        sent.clear()
        op = getattr(api.items, name); op(); op()
        print(name, "wire", sent, "entries", len(store))
        try:
            print(name, "302 ->", getattr(api.items, name + "_moved")())
        except Exception as e:
            print(name, "302 ->", type(e).__name__, e)

    Output today:
    upper wire [('GET', False), ('GET', True)] entries 1
    upper 302 -> {}
    lower wire [('GET', False), ('GET', False)] entries 0
    lower 302 -> HTTPStatusError get https://x.test/items/old returned 302

    Fix tried in a copy, operations/base.py:89: `self.method = str(method).upper()`.
    Output then:
    upper wire [('GET', False), ('GET', True)] entries 1
    upper 302 -> {}
    lower wire [('GET', False), ('GET', True)] entries 1
    lower 302 -> {}
    With the fix: full `tests` 1603 passed, 1 skipped; mypy and ruff clean.
    A method that is case-sensitive on purpose would be changed by the fix, but httpx2 already upper-cases it on the wire.

### Fix

```python
self.method     = str(method).upper()
```

**Trade-offs and behavior changes:**

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. A declared method is now upper case in `repr`, `list_operations` and the request. A method that is case-sensitive on purpose would change; httpx2 already upper-cases it on the wire.

### Test

Declare `operation("get", "/l")`, call it, assert `t.last.method == "GET"`.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- prints `get` on 3.12 and 3.14; fix alone passes suite, ruff, mypy; covers messages.method-E1 (this fault)

## operations.base-02: `errors=` on an operation is not checked

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/operations/base.py:95`. `BaseOperation.__init__`, line 95
- Files: `endpoint/src/endpoint/operations/base.py`, `endpoint/tests/test_binding.py`
- Depends: components.base-01
- Status: open
- Question: May `check_errors` become a public name in `endpoint.errors`? Recommended: Yes. Components and operations need it, and the layers allow no private place.
- Note: none

### Problem

From errors.rules-E1 (now components.base-01), the `errors=` half. A client's `ERRORS` is checked (I-015); the same map on an operation is accepted. A text key never matches, so the SDK's exception is silently not raised. A value that is not callable raises a bare `TypeError` at the first matching response. Low: mypy rejects the text key, and no example does it. The `ERRORS` attribute of a component belongs to components.base and is not fixed by this.

### Evidence

With `SETUP` of operations.arguments-01, `errors={"404": KeyError}` is accepted at class definition and `api.n.e()` sends the request. errors.rules-E1 (now components.base-01) has the 404 and `TypeError` output.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/operations/base.py:94-96`:

```python
        self.status     = status
        self.errors     = dict(errors)
        self.auth       = auth
```

### Context

- **Callers:** `BaseOperation` is used at `endpoint/src/endpoint/operations/awaited.py:37`, `endpoint/src/endpoint/operations/blocking.py:37`, `endpoint/src/endpoint/operations/declared.py:27`, `endpoint/src/endpoint/testing/definitions.py:52`, `endpoint/src/endpoint/testing/inventory.py:83`. Found by searching for the name.
- **Same fault elsewhere:** also reported as errors.rules-E1, below.
- **Related findings:** operations.arguments-01.

**errors.rules-E1, seen from `errors.rules`: Error maps on a component or an operation are not checked**

I-015 made `ERRORS = {"404": Missing}` on a client raise `ConfigurationError`. The same map on a `Namespace` or `Resource`, or in `errors=` of an operation, is accepted and never matches, so the SDK's own exception is silently not raised. A value that is not callable is also accepted there, and the first matching response raises a bare `TypeError`. `check_errors` is called only from `clients/base.py` line 141. This is an incomplete fix of I-015.

Verdict: revised -- reproduced on 3.12 and 3.14, but low: mypy refuses a text key, and no example has one. Covered in two parts

Same output on Python 3.12 and 3.14:
```python
from endpoint import Client, Namespace, namespace, operation, NotFoundError, HTTPStatusError
from endpoint.testing import MockTransport, Route

class Missing(NotFoundError): ...

class Things(Namespace[dict]):
    ERRORS = {"404": Missing}
    @operation.get("/")
    def one(self) -> dict: ...
    @operation.get("/", errors={"404": Missing})
    def two(self) -> dict: ...

class Api(Client):
    HOST = "https://api.test"
    @namespace("/things")
    def things(self) -> Things: ...

t = MockTransport([Route.json("GET", "/things", {}, 404)])
api = Api(transport=t)
for name in ("one", "two"):
    try: getattr(api.things, name)()
    except HTTPStatusError as e: print(name, type(e).__name__, e)

class Bad(Things):
    ERRORS = {404: "missing"}

class Api2(Client):
    HOST = "https://api.test"
    @namespace("/things")
    def things(self) -> Bad: ...

try: Api2(transport=t).things.one()
except Exception as e: print(type(e).__name__, e)
```
```
one NotFoundError GET https://api.test/things returned 404
two NotFoundError GET https://api.test/things returned 404
TypeError 'str' object is not callable
```

### Fix

**Decided when all findings were combined. This wins over the rest:**

- operations.base-02 needs components.base-01 (phase 7).
- operations.base-02 and components.base-01. Chosen: `check_errors` moves to `errors/rules.py`. Why: `components` and `operations` may not import `clients`.

**The verifier's correction. It wins over the first proposal below:**

With components.base-01 (which moves `check_errors` to `errors/rules.py` and exports it from `endpoint.errors`), only add `check_errors` to the `from endpoint.errors import (...)` block of operations/base.py and call `check_errors(self.errors)` after `self.errors = dict(errors)`. Nothing is exported from `endpoint.clients`. In clients/base.py the runtime line becomes `from endpoint.errors import check_errors, ConfigurationError`. Both together: no import cycle (each of errors, components, clients, operations, endpoint imports first), test_layers 159 passed, suite, ruff, mypy pass.

**First proposal:**

Export `check_errors` from `endpoint.clients` (`from .checks import check_errors`, and add it to `__all__`), then:

```python
from endpoint.clients import BaseClient, check_errors
...
        self.errors     = dict(errors)
        check_errors(self.errors)
```

**Trade-offs and behavior changes:**

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass (layer and public interface tests included). A bad map now raises `ConfigurationError` when the class is defined, so an SDK with a dead entry stops importing. The message says `ERRORS`, not `errors=`.

### Test

`pytest.raises(ConfigurationError)` around a class body declaring `errors={"404": KeyError}`.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

revised -- real on 3.12 and 3.14, but the fix must import from `errors`, not export from `clients`

## operations.base-03: A walk sends an iterator header with the first page only

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/operations/base.py:332-335`. `page_calls`, lines 332-335
- Files: `endpoint/src/endpoint/operations/base.py`, `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The comment says every page is sent these, so an iterator is read once and kept, but only query arguments are kept. A header with an encoder that takes an iterable is sent empty from the second page on, with no error. No example passes an iterator to a header.

### Evidence

With `SETUP` of operations.arguments-01, same on 3.14:

```python
list(api.n.h.pages(fields=(x for x in ["a", "b"])))
print([c.headers.get("fields") for c in t.calls])   # ['a,b', '']
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/operations/base.py:331-336`:

```python
        sent    = binding.arguments(args, kwargs, component.bound)
        for spec in binding.query:
            value = sent[spec.name]
            if isinstance(value, Iterator):
                sent[spec.name] = [*value]
        plan, runtime, first = self.prepare(component, (), sent)
```

### Context

- **Callers:** `BaseOperation` is used at `endpoint/src/endpoint/operations/awaited.py:37`, `endpoint/src/endpoint/operations/blocking.py:37`, `endpoint/src/endpoint/operations/declared.py:27`, `endpoint/src/endpoint/testing/definitions.py:52`, `endpoint/src/endpoint/testing/inventory.py:83`. Found by searching for the name.
- **Related findings:** operations.arguments-01.

### Fix

```python
for spec in (*binding.query, *binding.headers):
```

**Trade-offs and behavior changes:**

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass; output becomes `['a,b', 'a,b']`. In a walk, a header encoder now receives a list in place of the iterator. A single call is unchanged. Path arguments are left: a bound one is not in `sent`.

### Test

The script above, asserting both pages send `a,b`.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- second page sends `''` on 3.12 and 3.14; with the fix both send `a,b`; suite, ruff, mypy pass

## operations.base-04: Nothing in `tests` checks `auth=` on an operation

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/operations/base.py:275`. `plan_for`, line 275
- Files: `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

If `auth=False` were ignored, the client's credential would go to an operation declared public, and `tests` would pass. Only `examples/minecraft` tests notice (3 fail), and `tests` is meant to prove the package without the examples.

### Evidence

Mutation row 24 survives `tests`. The test below passes unchanged and fails under it.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 24 | 275 | Operation `auth=` ignored | `tests` (all) | survived | operations.base-04. `examples/minecraft` tests catch it, `tests/` does not |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/operations/base.py:274-276`:

```python

        auth = component.sends_auth() if self.auth is None else self.auth

```

### Context

- **Callers:** `BaseOperation` is used at `endpoint/src/endpoint/operations/awaited.py:37`, `endpoint/src/endpoint/operations/blocking.py:37`, `endpoint/src/endpoint/operations/declared.py:27`, `endpoint/src/endpoint/testing/definitions.py:52`, `endpoint/src/endpoint/testing/inventory.py:83`. Found by searching for the name.

### Fix

Add to `tests`:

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

**Trade-offs and behavior changes:**

None: a test only; checked it passes with no source change.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- the mutant passes `tests`; the proposed test passes unchanged and fails under it

## operations.base-05: Nothing tests that two components at one path keep their own plan

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/operations/base.py:224`. `call_key`, line 224
- Files: `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Without `lineage` in the key, two subclasses of a component mounted at one path share the first plan built, so one raises the other's errors and could decode into the other's `MODEL`. `tests` would pass.

### Evidence

Mutation row 18 survives. The test below passes unchanged and fails under it.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 18 | 224 | Plan key without lineage | `tests` (all) | survived | operations.base-05 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/operations/base.py:223-225`:

```python
        """Return what tells this operation from any other of a client."""
        return (self, prefix.template, lineage)

```

### Context

- **Callers:** `BaseOperation` is used at `endpoint/src/endpoint/operations/awaited.py:37`, `endpoint/src/endpoint/operations/blocking.py:37`, `endpoint/src/endpoint/operations/declared.py:27`, `endpoint/src/endpoint/testing/definitions.py:52`, `endpoint/src/endpoint/testing/inventory.py:83`. Found by searching for the name.

### Fix

Add to `tests`:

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

**Trade-offs and behavior changes:**

None: a test only; checked it passes with no source change.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- the mutant passes `tests`; the proposed test passes unchanged and fails under it

## operations.base-06: A relative next link is resolved against the first page, not the page that gave it

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/operations/base.py:308-359`. `BaseOperation.page_calls`; `url_call`
- Files: `endpoint/src/endpoint/operations/base.py`, `endpoint/docs/guides/pagination.md`, `endpoint/tests/test_binding.py`, `endpoint/src/endpoint/operations/pages.py`
- Depends: none
- Status: open
- Question: Resolve a relative next link against the page that gave it? Recommended: Yes, as RFC 3986 says. The guide documents the opposite today.
- Note: none

### Problem

`url_call(first, following, header)` joins `following` to the first page's URL. If page 1 links to another path or host and page 2 answers with a relative link, the walk asks the wrong address, with the caller's credentials when that is the client's own origin. RFC 3986 5.1.3 takes the URL used to fetch the document as the base, and `Response.links` already does so. The docstring and guide say "relative to the first page's", with no reason given.

### Evidence

Listing at `/n/items`, `next_page=lambda page, sent: page["next"]`. Page 1 gives `/v2/items/p2`, page 2 gives `p3`:

      requested: /n/items, /v2/items/p2, /n/p3
      expected:  /n/items, /v2/items/p2, /v2/items/p3

  Tested fix, in `page_calls`: set `call = first` before the loop, and pass `urljoin(call.request.url, following)` to `url_call` inside the `try`. It gives `/v2/items/p3`; the suite passes (2036 passed, 1 skipped). Credentials are still compared with the first page.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/operations/base.py:307-356`:

```python

    def page_calls(
        self,
        component: BaseComponent,
        args:      tuple[object, ...],
        kwargs:    Mapping[str, object],
    ) -> Generator[tuple[RequestPlan, Runtime, Call], Any, None]:
        """Yield the call for each page, and be sent the page it returned.

        Raises
        ------
        `DefinitionError`
            If the operation declares no `next_page`.
        `PaginationError`
            If `next_page` fails or returns something else, a page names
            one already visited, or `page_limit` is reached.
        """
        if self.next_page is None:
            raise DefinitionError(
                f"{self.fn.__qualname__!r} declares no next_page=, so it has "
                f"no pages to walk",
            )
        # Every page is sent these, so an iterator is read once and kept.
        binding = self.plan_for(component).binding
        sent    = binding.arguments(args, kwargs, component.bound)
        for spec in binding.query:
            value = sent[spec.name]
            if isinstance(value, Iterator):
                sent[spec.name] = [*value]
        plan, runtime, first = self.prepare(component, (), sent)

        header = runtime.idempotency_header
        guard  = PageGuard(self.page_limit)
        guard.start(page_token(first.request, header))
        page = yield plan, runtime, first
        while page is not None:
            following = self.read_next(page, sent)
            if following is None or following == "":
                return
            if isinstance(following, str):
                try:
                    call = url_call(first, following, header)
                except ValueError:
                    raise PaginationError(
                        f"{self.fn.__qualname__!r} was given a next page "
                        f"that is not a URL",
                    ) from None
            else:
                sent = {**sent, **following}
                call = self.prepare(component, (), sent)[2]
```

### Context

- **Callers:** `BaseOperation` is used at `endpoint/src/endpoint/operations/awaited.py:37`, `endpoint/src/endpoint/operations/blocking.py:37`, `endpoint/src/endpoint/operations/declared.py:27`, `endpoint/src/endpoint/testing/definitions.py:52`, `endpoint/src/endpoint/testing/inventory.py:83`; `url_call` is used at `endpoint/src/endpoint/operations/base.py:348`. Found by searching for the name.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- operations.paged_call-01 before -02. operations.pages-01 and -E1 edit the same docstring and guide.

**The verifier's correction. It wins over the first proposal:**

Three parts. In `page_calls`: `call = first` after the first `yield`, and inside the `try` `call = url_call(first, urljoin(call.request.url, following), header)` (import `urljoin`). `url_call` still compares origins with the first page. The docstring of `url_call` and docs/guides/pagination.md ("relative to the first page's") become "relative to the page that gave it".

### Test

See the correction or evidence above for the test, if one was written.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- page 3 is asked at /n/p3 on 3.12 and 3.14; no finding covers it; with the fix it is /v2/items/p3, suite, ruff, mypy pass

First reported as operations.pages-E1, from `operations.pages`.

## operations.base-07: Two mounts that differ only in fixed values count as one call

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/operations/base.py:218-224`. `BaseOperation.call_key`; `BaseOperation.prepare`; `walk_operations`
- Files: `endpoint/src/endpoint/operations/base.py`, `endpoint/src/endpoint/testing/inventory.py`, `endpoint/tests/test_inventory.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The key is the operation, the mount path template and the component classes. Values a mount fixes are not in it. So one class mounted twice at `/{year}/members` with `year=2025` and `year=2026` is one key. Calling one marks both as called, and `uncalled_operations` reports full coverage although one mount never ran. Its docstring says "Each mount of a component counts apart". `list_operations` lists both names.

### Evidence

3.12 and 3.14.
```python
class Members(Namespace[dict]):
    @operation("GET", "/")
    def list(self) -> dict: ...

class Api(Client):
    HOST = "https://a.test"
    @namespace(path="/{year}/members", year=2025)
    def y2025(self) -> Members: ...
    @namespace(path="/{year}/members", year=2026)
    def y2026(self) -> Members: ...

api = Api(transport=MockTransport([Route.json("GET", "/2025/members", {})]))
api.y2025.list()
print(uncalled_operations(api))     # [] ; expected y2026.list
```
No fix was tried.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/operations/base.py:217-225`:

```python

    def call_key(
        self,
        prefix:  PathTemplate,
        lineage: tuple[type[BaseComponent], ...],
    ) -> tuple[object, ...]:
        """Return what tells this operation from any other of a client."""
        return (self, prefix.template, lineage)

```

### Context

- **Callers:** `BaseOperation` is used at `endpoint/src/endpoint/operations/awaited.py:37`, `endpoint/src/endpoint/operations/blocking.py:37`, `endpoint/src/endpoint/operations/declared.py:27`, `endpoint/src/endpoint/testing/definitions.py:52`, `endpoint/src/endpoint/testing/inventory.py:83`; `walk_operations` is used at `endpoint/src/endpoint/testing/inventory.py:35`, `endpoint/src/endpoint/testing/inventory.py:69`, `endpoint/src/endpoint/testing/inventory.py:101`. Found by searching for the name.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- operations.base-07 must not change `Operation.call_key`, which is public.

**The verifier's correction. It wins over the first proposal:**

`Operation.call_key` is a public member, so do not add a parameter to it (tests/test_public_interface.py fails). Pair the fixed values with its key in `called` instead. In `BaseOperation.prepare` (operations/base.py, import `encode_segment` from endpoint.messages):
```python
runtime.called.add((
    self.call_key(component.prefix, component.lineage),
    frozenset(
        (name, encode_segment(component.bound[name]))
        for name in component.fixed
    ),
))
```
In `walk_operations` (testing/inventory.py) add the parameter `fixed: Mapping[str, object] | None = None`, pass `{**(fixed or {}), **value.statics}` down at each mount, and yield `(value.call_key(prefix, lineage), values)` (the same for `other`), where `values = frozenset((k, encode_segment(v)) for k, v in (fixed or {}).items())`. The plan cache is unchanged. One new edge, not tested: a mount fixing an unwritable value (`""`) would now make `list_operations` raise. Test:
```python
api = Api(transport=MockTransport([Route.json("GET", "/2025/members", {})]))  # Api as in Evidence
api.y2025.list()
assert [each.name for each in uncalled_operations(api)] == ["y2026.list"]
```

### Test

See the correction or evidence above for the test, if one was written.

### Verified

confirmed -- reproduced on 3.12 and 3.14: y2026.list was never called and uncalled_operations is empty; a fix now exists and passes everything

First reported as testing.inventory-E1, from `testing.inventory`.

## Considered

- auth.none-E1 (rejected) (a non-bool `auth=` counts as true): not made a finding. `auth` is typed `bool | None`, and `mypy --strict` rejects `@operation.get("/a", auth="yes")` with `[arg-type]`. The one text that invited `auth=NoAuth()` is fixed by auth.none-01.
- A relative next URL is resolved against the first page's URL, not the page it came from. `url_call` and `docs/guides/pagination.md` say so.
- `in_format` copies share `others`; a copy has no `formats`, so it never writes there.
- `page_calls` does not keep a body iterator: the JSON encoder refuses a generator with `RequestEncodingError`.
- `DefinitionError` for `unwrap=` with a stream or no `response=` is raised at decoration time, and tested.

Every mutation tried is in `../original/modules/operations.base.md`.

## Minor

- none

## Unproven

- none
