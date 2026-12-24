# Module: operations.results

- Stage: verified
- File: endpoint/src/endpoint/operations/results.py

## operations.results-01: Nothing tests that an empty body needs no media type

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/operations/results.py:58-59`. `process_response`, lines 58-59
- Files: `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

An operation with `media_type=` must accept an empty answer whatever it is labelled: many servers label an empty reply `text/html` or `text/plain`. Removing the `is_empty` guard would raise `ResponseDecodingError` for those, and `tests` would pass.

### Evidence

Mutation `Empty body's type checked` survives. The test below passes unchanged and fails under it.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 4 | 58 | Empty body's type checked | `tests` (all) | survived | operations.results-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/operations/results.py:57-60`:

```python

    if not reply.is_empty:
        check_media_type(plan.media_type, reply)
    return decode_body(runtime, reply, plan.response)
```

### Context

- **Callers:** `process_response` is used at `endpoint/src/endpoint/operations/awaited.py:61`, `endpoint/src/endpoint/operations/blocking.py:61`. Found by searching for the name.

### Fix

Add to `tests`:

```python
def test_an_empty_body_needs_no_media_type():
    class Items(Namespace):
        @operation.get("/x", media_type="application/json")
        def empty(self) -> dict: ...

    class Api(Client):
        HOST = "https://api.test"

        @namespace()
        def items(self) -> Items: ...

    t = MockTransport(fallback=lambda r: Response(
        200, {"content-type": "text/html"}, b"", r))
    assert Api(transport=t).items.empty() is None
```

**Trade-offs and behavior changes:**

None: a test only; checked it passes with no source change.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- the mutant passes `tests`; the proposed test passes unchanged and fails under it

## Considered

- `media_type="image/*"` would refuse every `image/png` answer. The option takes a media type, not a range; `docs/guides/models.md` says to use `headers=` to ask for something wider.
- `application/octet-stream` passes any declared type: it is what servers send when they do not know better.
- A stream's status is not checked here: the engine refuses it through `Call.accepts` before this runs.

Every mutation tried is in `../original/modules/operations.results.md`.

## Minor

- none

## Unproven

- none
