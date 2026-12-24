# operations.results
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## operations.results-01: Nothing tests that an empty body needs no media type
- Verdict:   confirmed -- the mutant passes `tests`; the proposed test passes unchanged and fails under it
- Final severity: low
- Where:     `process_response`, lines 58-59
- Type:      test
- Severity:  low
- Problem:   An operation with `media_type=` must accept an empty answer whatever it is labelled: many servers label an empty reply `text/html` or `text/plain`. Removing the `is_empty` guard would raise `ResponseDecodingError` for those, and `tests` would pass.
- Evidence:  Mutation `Empty body's type checked` survives. The test below passes unchanged and fails under it.
- Fix:       Add to `tests`:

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

- Trade-off: None: a test only; checked it passes with no source change.
- Test:      The test above.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 53 | Stream media type not checked | `tests` (all) | caught |  |
| 2 | 55 | Status not checked | `tests` (all) | caught |  |
| 3 | 56 | Expected status not reported | `tests` (all) | caught |  |
| 4 | 58 | Empty body's type checked | `tests` (all) | survived | operations.results-01 |
| 5 | 59 | Body media type not checked | `tests` (all) | caught |  |
| 6 | 71 | Unlabelled body refused | `tests` (all) | caught |  |
| 7 | 71 | `octet-stream` refused | `tests` (all) | caught |  |
| 8 | 71 | Declared parameters compared | `tests` (all) | caught |  |

Each run used `-x` on the whole `tests` folder. The unmutated copy passed: 1603 passed, 1 skipped.

## Considered and kept
- `media_type="image/*"` would refuse every `image/png` answer. The option takes a media type, not a range; `docs/guides/models.md` says to use `headers=` to ask for something wider.
- `application/octet-stream` passes any declared type: it is what servers send when they do not know better.
- A stream's status is not checked here: the engine refuses it through `Call.accepts` before this runs.

## Unproven
None.
