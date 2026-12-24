# Module: params.query

- Stage: verified
- File: endpoint/src/endpoint/params/query.py

## params.query-01: No test checks `send_none` on an ordinary parameter name

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/operations/arguments.py:161`, `encode_argument`
- Files: `endpoint/tests/test_binding.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

`Query(send_none=True)` could stop working for every plain parameter name and the suite would pass. The test that sends a lone `None` uses enum names only.

- **Actual:** the mutation below survives.
- **Expected:** a test fails. `Query` documents that a `None` value "is sent as an empty parameter".
- **Who meets it:** an API that reads an empty `cursor=` differently from none: low.
- **Why it is worth fixing:** `send_none` is in the operations guide, what it changes is what is sent, and the cost is one short test.

### Evidence

Mutation at `arguments.py:161`:

```python
        empty = marker.send_none and not marker.spread and spec.wire != spec.name
```

```text
3023 passed, 9 skipped, 8 xfailed     (Python 3.12)
3031 passed, 1 skipped, 8 xfailed     (Python 3.14)
```

### Cause

`endpoint/tests/test_encoding.py:288` uses `Query(Bound.LEAST, send_none=True)`, where the wire name differs from the parameter. The other use, `test_binding.py:1108`, spreads, which never sends an empty value.

### Context

- **Known as U-89.**
- **Callers:** every `Query(send_none=True)`.
- **Same fault elsewhere:** none.
- **Must keep working:** nothing changes.
- **Useful:** `serve` in `tests/library.py`.

### Fix

Test only.

- **Tried:** yes. The test below passes on the real code and fails on the mutation, on 3.12 and 3.14.
- **Behavior changes:** none
- **Trade-offs:** none
- **Rejected:** none

### Test

In `endpoint/tests/test_binding.py`:

```python
def test_send_none_sends_a_plain_name_empty():
    class Items(Resource[dict]):
        @operation.get("/")
        def find(
            self,
            cursor: Annotated[str | None, Query(send_none=True)] = None,
            size:   int | None                                  = None,
        ) -> dict: ...

    api = serve(Items)
    api.c.find()
    assert api.transport.last.query == (("cursor", ""),)
```

### Verified

- Applied the mutation: the whole suite passes on 3.12 (3023) and 3.14 (3031).
- Added the test: it passes on the real code and fails on the mutation, on both. ruff, mypy, pyright clean.

## Checked

- Every problem looked at here became a finding or proved wrong.
