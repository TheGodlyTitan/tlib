---
id: CONTRACT-0010
title: "The advice tells a registry user to use the registry"
type: contract
severity: low
status: fixed
where: "src/endpoint/adapters/libraries.py:52-55"
symbol: "adapter_advice"
files:
  - "src/endpoint/adapters/libraries.py"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "HUNT-001/adapters.libraries-04"
question: ""
answer: ""
note: ""
commits:
  - "62661a52606b6137d3e8a9595e8cf0c31eb291f7"
duplicate_of: ""
---

## Problem

From adapters.dumping-E1 (this fault). A dataclass holding a Pydantic model or msgspec struct goes to `StdlibAdapter`, because neither `model_libraries` nor `value_libraries` reads dataclass fields. The error then says to use `AdapterRegistry`, which the caller already uses. It does not say why that did not help.

## Evidence

`M` is a Pydantic model; `Box` is a dataclass with `card: object`; `B` is a dataclass with `card: M`.

    AdapterRegistry().encode(Box(M(name="a")))
      RequestEncodingError: cannot serialise Box as JSON: StdlibAdapter cannot write M; set ADAPTER = PydanticAdapter on the client, or AdapterRegistry to mix model libraries
    AdapterRegistry().decode(b'{"card":{"name":"a"}}', B)
      DefinitionError: StdlibAdapter cannot build M; set ADAPTER = PydanticAdapter on the client, or AdapterRegistry to mix model libraries

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/libraries.py:51-56`:

```python
        if owner is not None:
            return (
                f"{kind.__name__}; set ADAPTER = {owner} on the client, or "
                f"AdapterRegistry to mix model libraries"
            )
    return None
```

## Context

- **Callers:** `adapter_advice` is used at `endpoint/src/endpoint/adapters/dumping.py:51`, `endpoint/src/endpoint/adapters/structure.py:288`. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.dumping-E1, below.
- **Related findings:** adapters.dumping-01.

**adapters.dumping-E1, seen from `adapters.dumping`: AdapterRegistry cannot send a dataclass that holds a Pydantic model or msgspec struct**

Neither function looks inside dataclass fields. A dataclass holding a model goes to `StdlibAdapter`, for encoding and decoding. The error then tells the caller to use `AdapterRegistry`, which they already use. The registry docstring says a type naming a Pydantic model "anywhere in it" goes to `PydanticAdapter`. No example does this today.

Verdict: confirmed -- both errors reproduced; covered by adapters.libraries-04 (message only)

Script (same output on 3.12 and 3.14):

    import dataclasses as dc, pydantic
    from endpoint import AdapterRegistry
    class Model(pydantic.BaseModel): name: str
    @dc.dataclass
    class Box: card: object
    AdapterRegistry().encode(Box(Model(name="a")))
    AdapterRegistry().decode(b'{"card":{"name":"a"}}', dc.make_dataclass("B", [("card", Model)]))

    RequestEncodingError: cannot serialise Box as JSON: StdlibAdapter cannot write Model; set ADAPTER = PydanticAdapter on the client, or AdapterRegistry to mix model libraries
    DefinitionError: StdlibAdapter cannot build Model; set ADAPTER = PydanticAdapter on the client, or AdapterRegistry to mix model libraries

Legacy HUNT-001/adapters.libraries-04 · local/endpoint/hunts/001/findings.md:135 · local/endpoint/hunts/001/modules/adapters.libraries.md:296

`endpoint/src/endpoint/adapters/libraries.py:52-55`. `adapter_advice`, lines 52-55

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/adapters.libraries.md:121, trace.md:32. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 62661a5.

## Fix

Say the limit in the message.

    f"AdapterRegistry to mix model libraries, which does not look "
    f"inside a dataclass"

Tested alone: full tests, ruff and mypy pass. Reading the fields instead was considered and not proposed. It needs resolved hints on every call, and it would move a whole dataclass from `StdlibAdapter` to another library. That changes dataclasses that work today, such as `card: M | None` receiving `null`.

**Trade-offs and behavior changes:**

Only the message text changes. The one test that matches it looks for `ADAPTER = <name>`, which stays. It is also shown to users of a single adapter, where the extra words are harmless. No speed effect: it runs only on failure.

## Test

`pytest.raises(..., match="inside a dataclass")` on the two calls above.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

## Verified

confirmed -- both messages reproduced; fix and test pass, also beside adapters.dumping-01. Covers adapters.dumping-E1 (this fault)
