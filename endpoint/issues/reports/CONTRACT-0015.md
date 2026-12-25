---
id: CONTRACT-0015
title: "A body that mixes libraries raises `DefinitionError` naming `<class 'list'>`"
type: contract
severity: low
status: fixed
where: "src/endpoint/adapters/registry.py:112"
symbol: "AdapterRegistry.encode"
files:
  - "src/endpoint/adapters/registry.py"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "HUNT-001/adapters.registry-02"
question: ""
answer: ""
note: ""
commits:
  - "bcd9b80f5b21717359345727c203e603e1fd0749"
duplicate_of: ""
---

## Problem

A request body holding both a Pydantic model and a msgspec struct fails with `DefinitionError: <class 'list'> mixes msgspec and pydantic models; one type can be built by one library`. No declaration is wrong: the value passed to this call is. `ResponseAdapter.encode` promises `RequestEncodingError` when a value cannot be written, so `except RequestError` misses it. The message names the container class and talks about building a type, during a send. `pick_adapter` was written for declared types and `encode` reuses it.

## Evidence

Same output on 3.12 and 3.14:

    import msgspec, pydantic
    from endpoint import AdapterRegistry, Client
    from endpoint.messages import Response
    from endpoint.testing import MockTransport
    class Card(pydantic.BaseModel): id: int
    class Coin(msgspec.Struct): id: int
    wire = MockTransport(fallback=lambda q: Response(204, {}, b""))
    api = Client(host="https://x.test", transport=wire, adapter=AdapterRegistry())
    api.request("POST", "/x", None, body=[Card(id=1), Coin(1)])

    DefinitionError: <class 'list'> mixes msgspec and pydantic models; one type can be built by one library

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/registry.py:75-82`:

```python
        """Return the shared adapter for the libraries a type uses."""
        if len(found) > 1:
            listed = " and ".join(sorted(found))
            raise DefinitionError(
                f"{named!r} mixes {listed} models; one type can be built by "
                f"one library",
            )
        name = next(iter(found), "stdlib")
```

`endpoint/src/endpoint/adapters/registry.py:111-112`:

```python
                return adapter.encode(value)
        return self.pick_adapter(value_libraries(value), kind).encode(value)
```

## Context

- **Callers:** `AdapterRegistry` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`.

Legacy HUNT-001/adapters.registry-02 · local/endpoint/hunts/001/findings.md:157 · local/endpoint/hunts/001/modules/adapters.registry.md:125

`endpoint/src/endpoint/adapters/registry.py:112`, `endpoint/src/endpoint/adapters/registry.py:76-81`. `AdapterRegistry.encode`, line 112 (message from `pick_adapter`, lines 76-81)

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/adapters.registry.md:47, trace.md:54. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits bcd9b80.

## Fix

Check in `encode`, before `pick_adapter`.

    from endpoint.errors import (
        RequestEncodingError,
        DefinitionError,
    )
    ...
        found = value_libraries(value)
        if len(found) > 1:
            listed = " and ".join(sorted(found))
            raise RequestEncodingError(
                f"cannot serialise {kind.__name__} as JSON: it mixes {listed} "
                f"models, and one body is written by one library",
            )
        return self.pick_adapter(found, kind).encode(value)

Tested alone: full `tests` folder on 3.14 and 3.12, ruff, mypy and pyright pass.

**Trade-offs and behavior changes:**

Code that catches `DefinitionError` around a send stops catching this. Compared old and new on mixed list and dict, empty list, bytes, `None`, Pydantic with a dataclass, a tuple of structs, a set and a mixed decode: only the two mixed bodies differ. `adapter_for` still raises `DefinitionError` for a mixed declared type, as documented. Speed for a small body: 11.8 us before and 11.9 us after, then 12.4 and 12.4 (noise).

## Test

def test_a_body_mixing_libraries_is_an_encoding_error():
        with pytest.raises(RequestEncodingError, match="msgspec and pydantic"):
            AdapterRegistry().encode([PydanticRef(name="x"), StructRef("y")])

It fails on the current code (`DefinitionError`).

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

## Verified

confirmed -- reproduced; `RequestEncodingError` is what `encode` documents, and the fix and test pass
