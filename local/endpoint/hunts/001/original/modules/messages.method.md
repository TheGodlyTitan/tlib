# messages.method
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

None. The module has no finding of its own. One problem found while checking it belongs to `operations.base` (messages.method-E1).

## Elsewhere
### messages.method-E1: A lower-case method on a declared operation is never cached or redirected
- Verdict:   confirmed -- covered by operations.base-01
- Final severity: low
- Owner: operations.base-01
- Module:    operations.base
- Severity:  low
- Problem:   `operation("get", ...)` keeps `"get"` as written (`self.method = str(method)`, operations/base.py:89). `client.request("get", ...)` upper-cases it (engine/requests.py:179), and `Request.is_idempotent` upper-cases too. But the cache (engine/exchange.py:57) and redirect following (engine/hops.py:153) compare with `OpMethod.GET` exactly. httpx2 sends `GET` on the wire, so the call looks right but skips the cache, and a 301, 302, 307 or 308 is raised as an error. Low: the `operation.get` shortcut and `OpMethod` give upper case, and no example writes a lower-case method.
- Evidence:  Script, run with `PYTHONPATH=snapshot/src` on 3.14:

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

## Mutations
The unmutated copy passed first: 1603 passed, 1 skipped. Each run used `-x`; the result names the file of the first failing test.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 19 | `GET` value to lower case | full `tests` (`-x`) | caught: test_reliability | - |
| 2 | 20 | `POST` value to lower case | full `tests` (`-x`) | caught: test_core | - |
| 3 | 21 | `PUT` value to lower case | full `tests` (`-x`) | caught: test_messages | - |
| 4 | 22 | `PATCH` value to lower case | full `tests` (`-x`) | caught: test_messages | - |
| 5 | 23 | `DELETE` value to lower case | full `tests` (`-x`) | caught: test_core | - |
| 6 | 24 | `HEAD` value to lower case | full `tests` (`-x`) | caught: test_messages | - |
| 7 | 25 | `OPTIONS` value to lower case | full `tests` (`-x`) | caught: test_messages | - |
| 8 | 29 | Drop `GET` from `IDEMPOTENT_METHODS` | full `tests` (`-x`) | caught: test_reliability | - |
| 9 | 30 | Drop `PUT` from `IDEMPOTENT_METHODS` | full `tests` (`-x`) | caught: test_reliability | - |
| 10 | 31 | Drop `DELETE` from `IDEMPOTENT_METHODS` | full `tests` (`-x`) | caught: test_reliability | - |
| 11 | 32 | Drop `HEAD` from `IDEMPOTENT_METHODS` | full `tests` (`-x`) | caught: test_messages | - |
| 12 | 33 | Drop `OPTIONS` from `IDEMPOTENT_METHODS` | full `tests` (`-x`) | caught: test_reliability | - |
| 13 | 29 | Add `POST` to `IDEMPOTENT_METHODS` | full `tests` (`-x`) | caught: test_messages | - |
| 14 | 29 | Add `PATCH` to `IDEMPOTENT_METHODS` | full `tests` (`-x`) | caught: test_core | - |
| 15 | 25 | Add a member `TRACE` | full `tests` (`-x`) | caught: test_public_interface | - |
| 16 | 20 | Remove member `POST` and its set entry | full `tests` (`-x`) | does not import (`AttributeError: ... 'POST'`); not counted | - |
| 17 | 25 | Remove member `OPTIONS` and its set entry | full `tests` (`-x`) | caught: test_public_interface | - |
| 18 | 11 | `StrEnum` to `(str, Enum)` | full `tests` (`-x`) | caught: test_reliability | - |
| 19 | 28 | `frozenset({...})` to `set({...})` | full `tests` (`-x`) | survived pytest; mypy fails on it | Caught by mypy: `set[OpMethod]` is not `frozenset[str]` |
| 20 | 7 | Drop `"OpMethod"` from `__all__` | full `tests` (`-x`) | survived | Does not matter: nothing star-imports this module; `messages/__init__.py` names what it takes |
| 21 | 6 | Drop `"IDEMPOTENT_METHODS"` from `__all__` | full `tests` (`-x`) | survived | Does not matter: same reason as 20 |

## Considered and kept
- `OpMethod` repeats much of the standard library's `http.HTTPMethod` (Python 3.11+). It is a recorded public name, and the two differ: `HTTPMethod` also has `CONNECT` and `TRACE`. Swapping it would change the public interface and no caller suffers today.
- `TRACE` is not in `IDEMPOTENT_METHODS`, though HTTP counts it as safe. It is not an `OpMethod` member, no client here uses it, and leaving it out errs towards not retrying. `retry=True` allows it.
- `IDEMPOTENT_METHODS` is typed `frozenset[str]`, not `frozenset[OpMethod]`. Its readers test plain strings against it (engine/requests.py:97, messages/request.py:88).
- `IDEMPOTENT_METHODS` has no `_` and is not exported from `endpoint`. Two other modules read it, so it is shared inside the package and not part of the top-level public names.
- The docstring says a method outside the set is passed as a plain string. That works through `operation(...)` and `client.request(...)`, and docs/operations.md says the same.
- `PUT` and `DELETE` are retried without a key. HTTP defines both as idempotent.

## Unproven
- `QUERY` is not in `IDEMPOTENT_METHODS`, so a `QUERY` call is not retried unless `retry=True` or it carries a key. httpx2 knows the method. To settle it: check that the published HTTP specification for `QUERY` calls it idempotent (I did not check), and find an API that uses it. The present behaviour is the cautious one.
