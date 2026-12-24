# Module: adapters.registry

- Stage: verified
- File: endpoint/src/endpoint/adapters/registry.py

## adapters.registry-01: An adapter with no `convert()` raises the wrong error class in the registry

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/adapters/registry.py:99-103`. `AdapterRegistry.convert`, lines 99-103
- Files: `endpoint/src/endpoint/adapters/registry.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: Raise `ConfigurationError` for an adapter with no `convert`, as the engine does? Recommended: Yes. One existing test changes.
- Note: none

### Problem

From errors.configuration-E1 (this fault). The same fault raises two classes. A JSON-only adapter given as `adapter=` raises `ConfigurationError` (`engine/responses.py` 150-154). Registered in a registry, it raises `DefinitionError`, which `docs/guides/errors.md` defines as "A declaration is wrong". The declaration is fine here; the client's adapter cannot serve it. A caller who catches `ConfigurationError` misses the registry case. The history gives no reason for the difference.

### Evidence

Same output on Python 3.12 and 3.14:

    from endpoint import AdapterRegistry, Client
    from endpoint.messages import Response
    from endpoint.testing import MockTransport
    class JsonOnly:
        def decode(self, content, target): return 1
        def encode(self, value): return b"1"
    def csv(adapter):
        wire = MockTransport(fallback=lambda q: Response(200, {"content-type": "text/csv"}, b"a\n1\n"))
        try: Client(host="https://x.test", transport=wire, adapter=adapter).request("GET", "/x", complex)
        except Exception as e: print(type(e).__name__, "-", e)
    reg = AdapterRegistry(); reg.register(lambda kind: True, JsonOnly())
    csv(JsonOnly()); csv(reg)

    ConfigurationError - JsonOnly has no convert(), so it cannot build a model from a text/csv body
    DefinitionError - JsonOnly has no convert(), so it cannot build <class 'complex'> from a body that is not JSON

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/registry.py:98-104`:

```python
        adapter = self.adapter_for(target)
        if not isinstance(adapter, ModelConverter):
            raise DefinitionError(
                f"{type(adapter).__name__} has no convert(), so it cannot "
                f"build {target!r} from a body that is not JSON",
            )
        return adapter.convert(value, target)
```

### Context

- **Callers:** `AdapterRegistry` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as errors.configuration-E1, below.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`.

**errors.configuration-E1, seen from `errors.configuration`: One fault, an adapter with no `convert()`, raises two different classes**

An adapter without `convert()` given as `adapter=` raises `ConfigurationError` (engine/responses.py:150-154). The same adapter registered in an `AdapterRegistry` raises `DefinitionError` (adapters/registry.py:99-103). In both cases the request has already been sent. `DefinitionError` is documented as a malformed API declaration and `ConfigurationError` as a setting that cannot serve a request. A caller who catches `ConfigurationError` misses the registry case. tests/test_adapters.py:229 and tests/test_formats.py:346 each pin one of the two; I found no comment or doc giving a reason for the difference.

Verdict: confirmed -- reproduced on 3.12 and 3.14, with one request sent in both cases; already covered

Script, same output on Python 3.12 and 3.14:
```python
from endpoint import *
from endpoint.testing import MockTransport

class JsonOnly:
    def decode(self, content, target): ...
    def encode(self, value): ...

def run(adapter):
    wire = MockTransport(fallback=lambda r: Response(200, {"content-type": "text/csv"}, b"a\n1\n"))
    try:
        Client(host="https://x.test", transport=wire, adapter=adapter).request("GET", "/x", complex)
    except EndpointError as e:
        print(type(e).__name__, "-", e, "| requests sent:", len(wire.calls))

run(JsonOnly())
registry = AdapterRegistry()
registry.register(lambda kind: True, JsonOnly())
run(registry)
```
Output:
```
ConfigurationError - JsonOnly has no convert(), so it cannot build a model from a text/csv body | requests sent: 1
DefinitionError - JsonOnly has no convert(), so it cannot build <class 'complex'> from a body that is not JSON | requests sent: 1
```
Likely fix: `AdapterRegistry.convert` raises `ConfigurationError`, and test_adapters.py:229 expects it. Not tried. It changes which class a caller catches, so it is a small behaviour change.

### Fix

Raise `ConfigurationError`, and expect it in `tests/test_adapters.py` line 229 (that file already imports it).

    from endpoint.errors import (
        ConfigurationError,
        DefinitionError,
    )
    ...
        raise ConfigurationError(
            f"{type(adapter).__name__} has no convert(), so it cannot "
            f"build {target!r} from a body that is not JSON",
        )

Tested alone: full `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), ruff, mypy and pyright pass.

**Trade-offs and behavior changes:**

Code that catches `DefinitionError` for this case stops catching it. Both classes derive from `EndpointError`. The message is unchanged. Compared mixed, empty, bytes, `None`, set, tuple and dataclass bodies and a mixed decode: only this error's class differs.

### Test

`tests/test_adapters.py::test_a_registered_adapter_serves_only_the_types_it_matches` with `pytest.raises(ConfigurationError, ...)`. It fails on the current code.

### Verified

confirmed -- both classes reproduced; the fix passes with the changed test

## adapters.registry-02: A body that mixes libraries raises `DefinitionError` naming `<class 'list'>`

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/adapters/registry.py:112`, `endpoint/src/endpoint/adapters/registry.py:76-81`. `AdapterRegistry.encode`, line 112 (message from `pick_adapter`, lines 76-81)
- Files: `endpoint/src/endpoint/adapters/registry.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

A request body holding both a Pydantic model and a msgspec struct fails with `DefinitionError: <class 'list'> mixes msgspec and pydantic models; one type can be built by one library`. No declaration is wrong: the value passed to this call is. `ResponseAdapter.encode` promises `RequestEncodingError` when a value cannot be written, so `except RequestError` misses it. The message names the container class and talks about building a type, during a send. `pick_adapter` was written for declared types and `encode` reuses it.

### Evidence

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

### Cause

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

### Context

- **Callers:** `AdapterRegistry` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`.

### Fix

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

### Test

def test_a_body_mixing_libraries_is_an_encoding_error():
        with pytest.raises(RequestEncodingError, match="msgspec and pydantic"):
            AdapterRegistry().encode([PydanticRef(name="x"), StructRef("y")])

It fails on the current code (`DefinitionError`).

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- reproduced; `RequestEncodingError` is what `encode` documents, and the fix and test pass

## adapters.registry-03: No test registers two rules

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/adapters/registry.py:58`, `endpoint/src/endpoint/adapters/registry.py:69-71`, `endpoint/src/endpoint/adapters/registry.py:109-111`. `register` line 58, `adapter_for` lines 69-71, `encode` lines 109-111
- Files: `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`register` promises that the latest registration is asked first. Reversing that order, or asking only the newest rule when decoding or encoding, passes every test. Every test registers exactly one rule.

### Evidence

Mutations 1, 4 and 20 survive the full `tests` folder and `examples/pokemon/tests`.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 58 | `register` appends, so the oldest rule is asked first | tests, pokemon | survived | 03 |
| 4 | 69 | `adapter_for` asks only the newest rule | tests, pokemon | survived | 03 |
| 20 | 109 | `encode` asks only the newest rule | tests, pokemon | survived | 03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/adapters/registry.py:57-59`:

```python
        """
        self.rules.insert(0, (matches, adapter))

```

`endpoint/src/endpoint/adapters/registry.py:68-72`:

```python
        """
        for matches, adapter in self.rules:
            if matches(target):
                return adapter
        return self.pick_adapter(model_libraries(target), target)
```

`endpoint/src/endpoint/adapters/registry.py:108-112`:

```python
        kind = type(value)
        for matches, adapter in self.rules:
            if matches(kind):
                return adapter.encode(value)
        return self.pick_adapter(value_libraries(value), kind).encode(value)
```

### Context

- **Callers:** `AdapterRegistry` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`.

### Fix

Add to `tests/test_adapters.py`:

    class Named:
        def __init__(self, name): self.name = name
        def decode(self, content, target): return self.name
        def encode(self, value): return self.name.encode()

    def test_the_latest_registration_wins_and_older_ones_still_apply():
        registry = AdapterRegistry()
        registry.register(lambda kind: kind in (complex, range), Named("old"))
        registry.register(lambda kind: kind is complex, Named("new"))
        assert registry.decode(b"1", complex) == "new"
        assert registry.encode(1j)            == b"new"
        assert registry.decode(b"1", range)   == "old"
        assert registry.encode(range(1))      == b"old"

**Trade-offs and behavior changes:**

None for the library: a test only. It passes on the unchanged module and fails on each of mutations 1, 4 and 20.

### Test

The test above.

### Verified

confirmed -- mutants 1, 4 and 20 pass the full `tests` folder and each fails the proposed test

## adapters.registry-04: No test checks that the registry keeps its adapters

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/adapters/registry.py:83-90`. `pick_adapter`, lines 83-90
- Files: `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

If the registry built a new adapter on every call, each `PydanticAdapter` would lose its `TypeAdapter` cache. Every response would rebuild the validator. No test notices.

### Evidence

Mutation 8 (`if True:`) survives the full `tests` folder and `examples/pokemon/tests`. Cost, with `timeit` best of 5, decoding `list[Card]` of one item on 3.14: 9.5 us shared, 81 us when `registry.shared` is cleared before each call.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 8 | 83 | Adapters are not kept | tests, pokemon | survived | 04 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/adapters/registry.py:82-91`:

```python
        name = next(iter(found), "stdlib")
        if name not in self.shared:
            kinds: dict[str, Callable[[], ResponseAdapter]] = {
                "pydantic": PydanticAdapter,
                "msgspec":  MsgspecAdapter,
                "stdlib":   StdlibAdapter,
            }
            self.shared[name] = kinds[name]()
        return self.shared[name]

```

### Context

- **Callers:** `AdapterRegistry` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`.

### Fix

Add to `tests/test_adapters.py`:

    def test_a_registry_keeps_one_adapter_per_library():
        registry = AdapterRegistry()
        assert registry.adapter_for(int) is registry.adapter_for(str)

**Trade-offs and behavior changes:**

None for the library: a test only. It passes on the unchanged module and fails on mutation 8.

### Test

The test above.

### Verified

confirmed -- mutant 8 passes the full `tests` folder and fails the proposed test

## Considered

- The class docstring says a type naming a model "anywhere in it" goes to that library, but a dataclass or `TypedDict` field is not read. This is adapters.dumping-E1 (now adapters.libraries-04), already handled by adapters.libraries-04. Not repeated.
- A `pydantic.dataclasses` dataclass goes to `StdlibAdapter`, a circular body raises `RecursionError`, and `value_libraries` is slow on large bodies. All three are in `adapters.libraries` (01, 02, 03).
- Registered rules see only the whole declared type, or the body's own class. A rule for `Ref` does not serve `list[Ref]`. The `register` docstring says so.
- `pick_adapter`, `rules` and `shared` are public though only this module uses them. `pick_adapter` is in `tests/public_interface.txt`. Hiding it would change the public names and fix nothing.
- `pick_adapter` has no lock. Two threads can each build an adapter for one library; one replaces the other. The only loss is a cache entry.
- `register` does not check its arguments. The type hints describe them, and a wrong call fails on first use.
- `pick_adapter` builds the `kinds` dict only on a miss, at most once per library.
- `convert` repeats the protocol check in `engine/responses.py`. The engine sees only the registry, which has `convert`, so the check is needed here.

Every mutation tried is in `../original/modules/adapters.registry.md`.

## Minor

- none

## Unproven

- none
