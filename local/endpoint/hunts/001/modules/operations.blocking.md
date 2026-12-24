# Module: operations.blocking

- Stage: verified
- File: endpoint/src/endpoint/operations/blocking.py

## operations.blocking-01: A bound call reports a signature that still has `self`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/operations/blocking.py:50-51`, `endpoint/src/endpoint/operations/awaited.py:50-51`. `Caller.bound_call`, lines 50-51, and `AsyncCaller.bound_call`, lines 50-51
- Files: `endpoint/src/endpoint/operations/blocking.py`, `endpoint/src/endpoint/operations/awaited.py`, `endpoint/tests/test_pages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`update_wrapper(call, self.op.fn)` sets `__wrapped__` to the unbound function. `inspect.signature`, `help()` and tools that build a form or a tool schema from a signature then show `self`, and `signature.bind()` rejects a correct call. This covers every operation in both modes, and `.using(...)` calls.

### Evidence

Same output on 3.12 and 3.14:

      import inspect
      from endpoint import Client, Namespace, namespace, operation
      from endpoint.testing import MockTransport

      class N(Namespace):
          @operation.get("/{book_id}")
          def get(self, book_id: int) -> dict: ...
      class Api(Client):
          HOST = "https://api.test"
          @namespace(path="/n")
          def n(self) -> N: ...

      call = Api(transport=MockTransport()).n.get
      print(inspect.signature(call))       # (self, book_id: int) -> dict
      inspect.signature(call).bind(1)      # TypeError: missing a required argument: 'book_id'

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 2 | 51 | no update_wrapper | `pytest -x` (full) | survived | operations.blocking-01: its test also checks the name. |

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/operations/blocking.py:49-52`:

```python

        declared = self.op.fn
        update_wrapper(call, declared)
        setattr(call, "pages", self.walk)
```

`endpoint/src/endpoint/operations/awaited.py:49-52`:

```python

        declared = self.op.fn
        update_wrapper(call, declared)
        setattr(call, "pages", self.walk)
```

### Context

- **Callers:** `Caller` is used at `endpoint/src/endpoint/operations/blocking.py:69`; `AsyncCaller` is used at `endpoint/src/endpoint/operations/awaited.py:69`, `endpoint/src/endpoint/operations/declared.py:68`. Found by searching for the name.

### Fix

Wrap the bound method in both modules:

      from types import MethodType
      ...
      # Bound, so the signature it reports leaves `self` out.
      update_wrapper(call, MethodType(self.op.fn, self.obj))

  This replaces `declared = self.op.fn` and `update_wrapper(call, declared)`.

**Trade-offs and behavior changes:**

`call.__wrapped__` becomes a bound method instead of the function. No code in `src`, `tests` or `examples` reads `__wrapped__`. `__name__`, `__qualname__`, `__doc__`, `__module__` and `inspect.iscoroutinefunction` are unchanged (compared on a plain, an awaited, a `.using()`, a `functools.wraps`-decorated and an `*args` declaration). Reading the attribute goes from about 3.2 us to 4.4 us on 3.14, paid once per call. The full suite, mypy, pyright and ruff pass with the fix (2036 passed, 1 skipped).

### Test

In `tests/test_pages.py`; it fails today and passes with the fix:

      def test_a_bound_call_reports_its_name_and_signature_without_self():
          for client in (
              awaited.AsyncApi(transport=AsyncMockTransport()),
              blocking.Api(transport=MockTransport()),
          ):
              get = client.items.get
              assert get.__name__ == "get"
              assert list(inspect.signature(get).parameters) == ["item_id"]

### Verified

confirmed -- `(self, book_id: int)` and `bind(1)` fails on 3.12 and 3.14; with the fix `(book_id: int)`; suite, ruff, mypy pass

## Considered

- `call` is a closure with `pages`, `items` and `using` set on it, not a class: it stays a real function, which `test_an_operation_is_still_a_function` asks for.
- `send` closes only a stream on `ResponseDecodingError`: a `Response` is already read, and a rejected status is handled in the engine.
- `walk` calls `next(calls)` at once, so bad arguments fail before the loop starts.
- `send_pages` yields a page before `next_page` reads it, so a caller who changes the page changes what `next_page` sees. Reading it first would raise an error before the caller had the page.
- The same code as `awaited.py` with `await`: I-034 (closed) and the two-mode limit.

Every mutation tried is in `../original/modules/operations.blocking.md`.

## Minor

- none

## Unproven

- none
