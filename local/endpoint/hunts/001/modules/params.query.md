# Module: params.query

- Stage: verified
- File: endpoint/src/endpoint/params/query.py

## params.query-01: Nothing tests what `send_none` does, or that `spread` drops `None`

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/params/query.py:24-33`, `endpoint/src/endpoint/params/query.py:157-158`, `endpoint/src/endpoint/params/query.py:171`. `Query.send_none` and `Query.spread`, `params/query.py` lines 24-33 (behaviour in `operations/arguments.py` lines 157-158 and 171)
- Files: `endpoint/tests/test_declarations.py`
- Depends: operations.arguments-03
- Status: open
- Question: none
- Note: none

### Problem

`Query` documents "Whether a `None` value is sent as an empty parameter" and "Fields left `None` are omitted". No test checks either. A change that breaks them passes the suite, and every SDK using `send_none=True` or spreading a mapping would be affected. No example uses `send_none`.

### Evidence

Mutations 9, 10 and 11 below each pass the full `tests` folder (1603 passed, 1 skipped). `grep -rn send_none snapshot/tests` matches only the recorded public interface, `public_interface.txt`. The test below passes on the real code and fails on each of the three mutants.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 9 | arguments.py 158 | `None` always returns `[]`, so `send_none` is ignored | full `tests` | survived | params.query-01 |
| 10 | arguments.py 171 | remove `if item is not None` from the spread | full `tests` | survived | params.query-01 |
| 11 | query.py 34 | add `__post_init__` forcing `send_none` to `False` | full `tests` | survived | params.query-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/params/query.py:23-34`:

```python
    send_none : `bool`
        Whether a `None` value is sent as an empty parameter. False omits
        the parameter entirely, which is what most APIs expect.
    spread : `bool`
        Whether the value is a model or mapping whose fields are each a
        query parameter of their own. Fields left `None` are omitted.
    """

    style:     QueryStyle = QueryStyle.REPEAT
    send_none: bool       = False
    spread:    bool       = False

```

### Context

- **Callers:** not searched: the finding names no single function or class.

### Fix

**The verifier's correction. It wins over the first proposal below:**

No test of its own is needed. The code under test is `operations/arguments.py`.

**First proposal:**

Add a test, for example to `tests/test_declarations.py`:

```python
from typing import Annotated, Any

from endpoint import Client, Namespace, Query, namespace, operation
from endpoint.testing import MockTransport
from endpoint.messages import Response


class Items(Namespace[dict]):
    PATH = "/items"

    @operation.get("/")
    def search(
        self,
        cursor:  Annotated[str | None, Query(send_none=True)] = None,
        filters: Annotated[dict[str, Any] | None, Query(spread=True)] = None,
    ) -> None: ...


class Api(Client):
    HOST = "https://api.test"

    @namespace()
    def items(self) -> Items: ...


def test_send_none_and_spread_omission():
    transport = MockTransport(fallback=lambda r: Response(204, {}, b"", r))
    api = Api(transport=transport)
    api.items.search(filters={"q": "x", "page": None})
    assert transport.last.query_map == {"cursor": [""], "q": ["x"]}
```

The spread argument here uses a mapping on purpose. A dataclass already loses its `None` fields in the adapter, so it cannot catch mutation 10.

**Trade-offs and behavior changes:**

None. Only a test is added. Added as `tests/test_query_marker.py` in a copy: 1604 passed, 1 skipped on 3.14; 1602 passed, 3 skipped on 3.12; ruff and mypy pass.

### Test

The test above.

### Verified

revised -- real gap, but a duplicate: the test of operations.arguments-03 fails on mutations 9, 10 and 11

## Considered

- A `None` inside a mapping is sent as `name[key]=`, even with `send_none=False` (`ids[gte]=`, or `w[u]=` from a nested mapping in a spread). `send_none` is about the argument, and `flatten_pairs` documents that a nested `None` is written as empty text. A nested dataclass drops its `None` fields, so only plain mappings behave this way. No example passes a mapping as a query value.
- A spread mapping holding a class with its own `__str__` raises `RequestEncodingError` ("Sku is not JSON serialisable"), although the same object works as a direct argument. `to_builtins` states that spread values are written as the same model's JSON body would be, and the body refuses it too.
- The docstring says `style` applies to "a list, tuple or set". `is_collection` also takes other sequences and iterators. Nothing is misled: they are treated the same way.
- `alias` is ignored when `spread` is set. A spread argument has no name of its own, which is the meaning of `spread`. The one exception is params.query-E1 (now operations.arguments-01).
- `style` is not checked when the marker is built, so `Query(style="csv")` fails only at call time. The annotation is `QueryStyle`, so a type checker rejects it.
- `Query` holds three fields and `location`. It belongs in `params` beside the other markers, and its only dependency is `QueryStyle`, which `messages` owns because the encoder uses it.

Every mutation tried is in `../original/modules/params.query.md`.

## Minor

- none

## Unproven

- none
