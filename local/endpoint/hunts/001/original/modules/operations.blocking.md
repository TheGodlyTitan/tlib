# operations.blocking
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## operations.blocking-01: A bound call reports a signature that still has `self`
- Verdict:   confirmed -- `(self, book_id: int)` and `bind(1)` fails on 3.12 and 3.14; with the fix `(book_id: int)`; suite, ruff, mypy pass
- Final severity: low
- Where:     `Caller.bound_call`, lines 50-51, and `AsyncCaller.bound_call`, lines 50-51
- Type:      bug
- Severity:  low
- Problem:   `update_wrapper(call, self.op.fn)` sets `__wrapped__` to the unbound function. `inspect.signature`, `help()` and tools that build a form or a tool schema from a signature then show `self`, and `signature.bind()` rejects a correct call. This covers every operation in both modes, and `.using(...)` calls.
- Evidence:  Same output on 3.12 and 3.14:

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

- Fix:       Wrap the bound method in both modules:

        from types import MethodType
        ...
        # Bound, so the signature it reports leaves `self` out.
        update_wrapper(call, MethodType(self.op.fn, self.obj))

    This replaces `declared = self.op.fn` and `update_wrapper(call, declared)`.
- Trade-off: `call.__wrapped__` becomes a bound method instead of the function. No code in `src`, `tests` or `examples` reads `__wrapped__`. `__name__`, `__qualname__`, `__doc__`, `__module__` and `inspect.iscoroutinefunction` are unchanged (compared on a plain, an awaited, a `.using()`, a `functools.wraps`-decorated and an `*args` declaration). Reading the attribute goes from about 3.2 us to 4.4 us on 3.14, paid once per call. The full suite, mypy, pyright and ruff pass with the fix (2036 passed, 1 skipped).
- Test:      In `tests/test_pages.py`; it fails today and passes with the fix:

        def test_a_bound_call_reports_its_name_and_signature_without_self():
            for client in (
                awaited.AsyncApi(transport=AsyncMockTransport()),
                blocking.Api(transport=MockTransport()),
            ):
                get = client.items.get
                assert get.__name__ == "get"
                assert list(inspect.signature(get).parameters) == ["item_id"]

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 64 | unreadable stream left open | `pytest -x` (full) | caught (pytest) | - |
| 2 | 51 | no update_wrapper | `pytest -x` (full) | survived | operations.blocking-01: its test also checks the name. |
| 3 | 53 | items is pages | `pytest -x` (full) | caught (pytest) | - |
| 4 | 69 | using ignores the format | `pytest -x` (full) | caught (pytest) | - |
| 5 | 74 | walk prepares lazily | `pytest -x` (full) | caught (pytest) | - |
| 6 | 89 | pages not unwrapped | `pytest -x` (full) | caught (pytest) | - |
| 7 | 91 | next_page given unwrapped page | `pytest -x` (full) | caught (pytest) | - |
| 8 | 48 | call not unwrapped | `pytest -x` (full) | caught (pytest) | - |
| 9 | 62 | no handling of decode error | `pytest -x` (full) | caught (pytest) | - |

## Considered and kept
- `call` is a closure with `pages`, `items` and `using` set on it, not a class: it stays a real function, which `test_an_operation_is_still_a_function` asks for.
- `send` closes only a stream on `ResponseDecodingError`: a `Response` is already read, and a rejected status is handled in the engine.
- `walk` calls `next(calls)` at once, so bad arguments fail before the loop starts.
- `send_pages` yields a page before `next_page` reads it, so a caller who changes the page changes what `next_page` sees. Reading it first would raise an error before the caller had the page.
- The same code as `awaited.py` with `await`: I-034 (closed) and the two-mode limit.

## Unproven
None.
