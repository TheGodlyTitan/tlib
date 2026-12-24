# Module: adapters.dumping

- Stage: verified
- File: endpoint/src/endpoint/adapters/dumping.py

## adapters.dumping-01: A PydanticAdapter client is told that StdlibAdapter cannot write the value

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/adapters/dumping.py:52`. `plain_value`, line 52
- Files: `endpoint/src/endpoint/adapters/dumping.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`PydanticAdapter.dump_model` falls back to `plain_value`. A msgspec struct in a body then fails with "StdlibAdapter cannot write ...", although the client uses `PydanticAdapter`. The reader looks for an adapter they never set. The advice after the semicolon is correct.

### Evidence

Callers of `plain_value`: `adapters/stdlib.py` and `adapters/pydantic.py`. Script (same output on 3.12 and 3.14):

    import msgspec
    from endpoint import PydanticAdapter
    class Card(msgspec.Struct): name: str
    PydanticAdapter().encode({"c": Card("a")})

    RequestEncodingError: cannot serialise dict as JSON: StdlibAdapter cannot write Card; set ADAPTER = MsgspecAdapter on the client, or AdapterRegistry to mix model libraries

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/dumping.py:51-53`:

```python
    if (advice := adapter_advice(kind)) is not None:
        raise TypeError(f"StdlibAdapter cannot write {advice}")
    raise TypeError(f"{kind.__name__} is not JSON serialisable")
```

### Context

- **Callers:** `plain_value` is used at `endpoint/src/endpoint/adapters/pydantic.py:113`. Found by searching for the name.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- The first ones, up to adapters.dumping-01, and transports.httpx_messages-04 change code or messages. The rest are wording only, which Haiku can do.

**First proposal:**

Do not name the adapter:

    raise TypeError(f"this adapter cannot write {advice}")

**Trade-offs and behavior changes:**

Only the message text changes, for `StdlibAdapter`, `PydanticAdapter` and `AdapterRegistry`. No test, example or doc matches the old text (grep for "cannot write" and "set ADAPTER"). Full `tests` with the fix and the test below: 1604 passed, 1 skipped; ruff and mypy clean. `structure.py` keeps its own "StdlibAdapter cannot build", which only `StdlibAdapter` reaches.

### Test

In `tests/test_adapters.py`. It fails without the fix.

    def test_the_advice_does_not_name_an_adapter_in_use():
        with pytest.raises(RequestEncodingError) as caught:
            PydanticAdapter().encode(msgspec.defstruct("Card", [])())
        assert "StdlibAdapter cannot" not in str(caught.value)

### Verified

confirmed -- message reproduced; fix and test pass

## adapters.dumping-02: No test checks datetime, time or set output, or that a dataclass class is refused

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/adapters/dumping.py:35`, `endpoint/src/endpoint/adapters/dumping.py:43-46`, `endpoint/src/endpoint/adapters/dumping.py:18`, `endpoint/src/endpoint/adapters/dumping.py:21`. `plain_value` lines 35 and 43-46, `TEMPORAL` line 18, `SETS` line 21
- Files: `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Four breaks pass the whole suite. A datetime could be sent as `2026-01-02 03:04:00` (no `T`). A `time` or a plain `set` could become an encoding error. A dataclass class passed by mistake could be sent as its defaults instead of being refused. The current code is correct in all four.

### Evidence

Mutations 5, 8, 10 and 13 below survived the full `tests` folder (1603 passed, 1 skipped).

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 5 | 35 | No `not isinstance(value, type)` guard | All | survived | adapters.dumping-02 |
| 8 | 18 | `TEMPORAL = (date,)` | All | survived | adapters.dumping-02 |
| 10 | 44 | `str(value)` instead of `isoformat()` | All | survived | adapters.dumping-02 |
| 13 | 21 | `SETS = (frozenset,)` | All | survived | adapters.dumping-02 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/adapters/dumping.py:17-22`:

```python

TEMPORAL = (date, time)
"""Types written in ISO 8601 form; `date` also covers `datetime`."""

SETS = (set, frozenset)
"""Types written as a JSON array, in no guaranteed order."""
```

`endpoint/src/endpoint/adapters/dumping.py:34-36`:

```python
    """
    if is_dataclass(value) and not isinstance(value, type):
        return {
```

`endpoint/src/endpoint/adapters/dumping.py:42-47`:

```python
        return value.value
    if isinstance(value, TEMPORAL):
        return value.isoformat()
    if isinstance(value, SETS):
        return list(value)
    if isinstance(value, PARSED):
```

### Context

- **Callers:** `plain_value` is used at `endpoint/src/endpoint/adapters/pydantic.py:113`; `TEMPORAL` is used at `endpoint/src/endpoint/adapters/dumping.py:43`. Found by searching for the name.

### Fix

Add the tests below. No source change.

**Trade-offs and behavior changes:**

Four more test cases. Checked: full `tests` 1607 passed, 1 skipped; ruff and mypy clean.

### Test

In `tests/test_adapters.py`, with `from datetime import date, datetime, time`. Each of the four mutants fails with them.

    @pytest.mark.parametrize("value, sent", [
        (datetime(2026, 1, 2, 3, 4), b'"2026-01-02T03:04:00"'),
        (time(3, 4), b'"03:04:00"'),
        ({1}, b"[1]"),
    ])
    def test_a_value_json_lacks_is_written_in_its_wire_form(value, sent):
        assert StdlibAdapter().encode(value) == sent


    def test_a_dataclass_itself_is_not_written():
        with pytest.raises(RequestEncodingError):
            StdlibAdapter().encode(Crate)

### Verified

confirmed -- mutants 5, 8, 10 and 13 pass the full `tests` folder and each fails the proposed tests

## Considered

- The rewrite in e69ba45 does not change behaviour. The old and new functions gave the same result or the same error on 19 inputs: empty and nested dataclasses, a dataclass class, aliases, enums and flags, date, datetime, time, sets, UUID, NaN Decimal, bytes, unknown objects, both model libraries and an unset `init=False` field. Removing `datetime` from the tuple is safe, as it is a subclass of `date`.
- `Decimal` and `UUID` are written as JSON strings. `StdlibAdapter` reads them back from strings through the same `PARSED` tuple.
- Importing `PARSED` from `structure` keeps one list for both directions.
- `None` is left out only for dataclass fields, not for dict entries. `docs/guides/models.md` and a test say so.
- A dataclass field with `init=False` is sent although decoding does not read it. It is part of the object the caller built.
- Mappings that are not `dict`, and iterables such as `range` or a deque, are refused with a clear `RequestEncodingError`. This is what `json` does, and I found no caller that sends one.
- An `init=False` field that was never set raises a raw `AttributeError`. The object is broken, and the error names the attribute.
- `elsewhere.md` has no entry for this module.

Every mutation tried is in `../original/modules/adapters.dumping.md`.

## Minor

- none

## Unproven

- none
