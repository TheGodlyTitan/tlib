---
id: CONTRACT-0008
title: "A PydanticAdapter client is told that StdlibAdapter cannot write the value"
type: contract
severity: low
status: fixed
where: "src/endpoint/adapters/dumping.py:52"
symbol: "plain_value"
files:
  - "src/endpoint/adapters/dumping.py"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "HUNT-001/adapters.dumping-01"
question: ""
answer: ""
note: ""
commits:
  - "89bcef3585eb3f0ee4191097cdcad180034e2630"
duplicate_of: ""
---

## Problem

`PydanticAdapter.dump_model` falls back to `plain_value`. A msgspec struct in a body then fails with "StdlibAdapter cannot write ...", although the client uses `PydanticAdapter`. The reader looks for an adapter they never set. The advice after the semicolon is correct.

## Evidence

Callers of `plain_value`: `adapters/stdlib.py` and `adapters/pydantic.py`. Script (same output on 3.12 and 3.14):

    import msgspec
    from endpoint import PydanticAdapter
    class Card(msgspec.Struct): name: str
    PydanticAdapter().encode({"c": Card("a")})

    RequestEncodingError: cannot serialise dict as JSON: StdlibAdapter cannot write Card; set ADAPTER = MsgspecAdapter on the client, or AdapterRegistry to mix model libraries

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/dumping.py:51-53`:

```python
    if (advice := adapter_advice(kind)) is not None:
        raise TypeError(f"StdlibAdapter cannot write {advice}")
    raise TypeError(f"{kind.__name__} is not JSON serialisable")
```

## Context

- **Callers:** `plain_value` is used at `endpoint/src/endpoint/adapters/pydantic.py:113`. Found by searching for the name.

Legacy HUNT-001/adapters.dumping-01 · local/endpoint/hunts/001/findings.md:114 · local/endpoint/hunts/001/modules/adapters.dumping.md:6

`endpoint/src/endpoint/adapters/dumping.py:52`. `plain_value`, line 52

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/adapters.dumping.md:5, trace.md:11. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 89bcef3.

## Fix

**Decided when all findings were combined. This wins over the rest:**

- The first ones, up to adapters.dumping-01, and transports.httpx_messages-04 change code or messages. The rest are wording only, which Haiku can do.

**First proposal:**

Do not name the adapter:

    raise TypeError(f"this adapter cannot write {advice}")

**Trade-offs and behavior changes:**

Only the message text changes, for `StdlibAdapter`, `PydanticAdapter` and `AdapterRegistry`. No test, example or doc matches the old text (grep for "cannot write" and "set ADAPTER"). Full `tests` with the fix and the test below: 1604 passed, 1 skipped; ruff and mypy clean. `structure.py` keeps its own "StdlibAdapter cannot build", which only `StdlibAdapter` reaches.

## Test

In `tests/test_adapters.py`. It fails without the fix.

    def test_the_advice_does_not_name_an_adapter_in_use():
        with pytest.raises(RequestEncodingError) as caught:
            PydanticAdapter().encode(msgspec.defstruct("Card", [])())
        assert "StdlibAdapter cannot" not in str(caught.value)

## Verified

confirmed -- message reproduced; fix and test pass
