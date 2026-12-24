# Module: adapters.libraries

- Stage: verified
- File: endpoint/src/endpoint/adapters/libraries.py

## adapters.libraries-01: AdapterRegistry sends a Pydantic dataclass to StdlibAdapter, which silently drops aliased values

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/libraries.py:76-81`. `model_libraries`, lines 76-81
- Files: `endpoint/src/endpoint/adapters/libraries.py`, `endpoint/tests/test_adapters.py`
- Depends: adapters.pydantic-02
- Status: open
- Question: Send Pydantic dataclasses the way Pydantic models are sent? Recommended: Yes. Aliases are dropped today and a default can replace the value. As with models, a `SecretStr` field would then be sent as `**********`, where today it raises an error.
- Note: none

### Problem

A `pydantic.dataclasses.dataclass` has a user module in its MRO, not `pydantic`. So the registry picks `StdlibAdapter`. That adapter does not know `Field(alias=...)`. A required aliased field fails with an error that blames the response. An aliased field with a default is filled with the default, with no error. This hits anyone who uses `AdapterRegistry` with Pydantic dataclasses. No example client does this today.

### Evidence

Script, same output on 3.12 and 3.14:

    import pydantic, pydantic.dataclasses
    from endpoint import AdapterRegistry, PydanticAdapter
    @pydantic.dataclasses.dataclass
    class Card: card_name: str = pydantic.Field("unnamed", alias="cardName")
    for a in (AdapterRegistry(), PydanticAdapter()):
        print(type(a).__name__, a.decode(b'{"cardName":"Pikachu"}', Card))

    AdapterRegistry Card(card_name='unnamed')
    PydanticAdapter Card(card_name='Pikachu')

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/libraries.py:75-82`:

```python
        opened = (*opened, alias)
    found  = {
        base.__module__.partition(".")[0]
        for base in getattr(target, "__mro__", ())
    }
    nested = [model_libraries(each, opened) for each in get_args(target)]
    return MODEL_LIBRARIES.intersection(found).union(*nested)

```

### Context

- **Callers:** `model_libraries` is used at `endpoint/src/endpoint/adapters/libraries.py:80`, `endpoint/src/endpoint/adapters/libraries.py:91`, `endpoint/src/endpoint/adapters/registry.py:72`. Found by searching for the name.
- **Related findings:** adapters.registry-02.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- adapters.pydantic-02 and adapters.libraries-01 only work together.

**The verifier's correction. It wins over the first proposal below:**

Severity only by brief.md's caller rule; it would be medium if Pydantic dataclasses count as ordinary use, since a default silently replaces the sent value. Trade-off with adapters.registry-02 applied too: a body mixing a Pydantic dataclass and a msgspec struct, which is sent today, raises `RequestEncodingError`, not `DefinitionError`. Encoding by alias also needs adapters.pydantic-02.

**First proposal:**

In `model_libraries`, after `found` is built. It still imports nothing. `__pydantic_validator__` is present on a Pydantic dataclass at the floor, 2.4.2, and absent on a stdlib dataclass (checked by installing 2.4.2).

    if hasattr(target, "__pydantic_validator__"):
        found.add("pydantic")

Tested alone: full tests (2036 passed, 1 skipped), ruff, mypy and pyright pass.

**Trade-offs and behavior changes:**

A Pydantic dataclass now goes to `PydanticAdapter`, so its own config applies.
- `extra="forbid"` now rejects extra keys. Before, they were dropped.
- A Pydantic dataclass together with a msgspec struct, in one type (`PD | Struct`) or one body (`[PD(), Struct()]`), now raises `DefinitionError`. Before, `MsgspecAdapter` took it.
- A subclass made with the stdlib `@dataclass` is routed to Pydantic too.
- Validation error text changes.
- Encoded bytes are the same for a plain Pydantic dataclass: both adapters use `plain_value`. Aliases are still not written; that is adapters.dumping-E2 (now adapters.pydantic-02).
- Speed: `model_libraries(list[int])` went from 3.9 us to 4.1-4.7 us. Encoding 10,000 rows took 82-94 ms against 83 ms before, which is mostly run-to-run noise.

### Test

@pydantic.dataclasses.dataclass
    class Al: card_name: str = pydantic.Field(alias="cardName")

    def test_a_pydantic_dataclass_is_built_by_pydantic():
        assert AdapterRegistry().decode(b'{"cardName":"x"}', Al).card_name == "x"

It fails on the current code and passes with the fix.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- reproduced on 3.12 and 3.14 and the fix works, also on pydantic 2.4.2; no example uses a Pydantic dataclass, so low Severity was medium when first reported.

## adapters.libraries-02: AdapterRegistry.encode raises a bare RecursionError for a circular or deeply nested body

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/libraries.py:84-92`. `value_libraries`, lines 84-92
- Files: `endpoint/src/endpoint/adapters/libraries.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`value_libraries` recurses with no guard, before any adapter runs. A circular body raises `RecursionError`, not `RequestEncodingError`. A body nested 498 deep also fails (3.12 and 3.14), though `StdlibAdapter` alone writes 2,000 levels. Callers who catch Endpoint errors miss it.

### Evidence

Output on 3.12 and 3.14. `c = []; c.append(c)`; `deep` is a list nested 2,000 deep.

    StdlibAdapter().encode(c)       RequestEncodingError: ... Circular reference detected
    PydanticAdapter().encode(c)     RequestEncodingError: ... Circular reference detected
    AdapterRegistry().encode(c)     RecursionError: maximum recursion depth exceeded
    StdlibAdapter().encode(deep)    4001 bytes
    AdapterRegistry().encode(deep)  RecursionError: maximum recursion depth exceeded

`tests/test_adapters.py::test_a_value_holding_itself_is_an_encoding_error` lists four adapters and leaves out `AdapterRegistry`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/libraries.py:83-92`:

```python

def value_libraries(value: Any) -> frozenset[str]:
    """Return which of `MODEL_LIBRARIES` a value's own models come from."""
    if isinstance(value, dict):
        items = list(value.values())
    elif isinstance(value, (list, tuple, set, frozenset)):
        items = list(value)
    else:
        return model_libraries(type(value))
    return frozenset().union(*(value_libraries(item) for item in items))
```

### Context

- **Callers:** `value_libraries` is used at `endpoint/src/endpoint/adapters/libraries.py:92`, `endpoint/src/endpoint/adapters/registry.py:112`. Found by searching for the name.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- adapters.libraries-02 and -03. Chosen: -02 first, then -03 without a cache. Why: Same speed for dictionaries, nothing kept in memory.

**First proposal:**

Walk with a list instead of recursion. `seen` keeps each container alive, so an `id` cannot be reused.

    def value_libraries(value: Any) -> frozenset[str]:
        """Return which of `MODEL_LIBRARIES` a value's own models come from."""
        found: set[str]       = set()
        seen:  dict[int, Any] = {}
        pending               = [value]
        while pending:
            item = pending.pop()
            if not isinstance(item, (dict, list, tuple, set, frozenset)):
                found |= model_libraries(type(item))
            elif id(item) not in seen:
                seen[id(item)] = item
                pending += item.values() if isinstance(item, dict) else item
        return frozenset(found)

Tested alone: full tests, ruff, mypy and pyright pass.

**Trade-offs and behavior changes:**

Compared old and new on a shared (not circular) list, mixed libraries, tuple with set, a `dict` subclass with its own `values()`, `deque` and an empty dict: same results. A container that appears twice is now walked once. A body about 22,000 deep still raises a bare `RecursionError`, now from `json` in `StdlibAdapter` (adapters.base-E2 (now adapters.pydantic-06, adapters.stdlib-02, adapters.dictionary-02)). Speed: 10,000 rows 78 ms to 71 ms; a small body 8.1 us to 7.8 us.

### Test

Add `AdapterRegistry` to the parameters of `test_a_value_holding_itself_is_an_encoding_error`.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- reproduced; with the fix circular bodies give `RequestEncodingError` and 498 and 2,000 levels are written; 100,000 still fails in `json` (adapters.base-E2 (now adapters.pydantic-06, adapters.stdlib-02, adapters.dictionary-02))

## adapters.libraries-03: Choosing the library for a body costs ten times as much as writing it

- Severity: low
- Type: performance
- Where: `endpoint/src/endpoint/adapters/libraries.py:91-92`, `endpoint/src/endpoint/adapters/libraries.py:72-81`. `value_libraries`, lines 91-92; `model_libraries`, lines 72-81
- Files: `endpoint/src/endpoint/adapters/libraries.py`, `endpoint/tests/test_adapters.py`
- Depends: adapters.libraries-02, adapters.libraries-05, adapters.libraries-06
- Status: open
- Question: none
- Note: none

### Problem

Every leaf value in a body is classified again: MRO walk, `get_args`, set intersection and union. This runs on every `AdapterRegistry.encode`. It matters only for large bodies.

### Evidence

`timeit`, best of 5, Python 3.14 (3.12 gives similar times). Body `{"rows": [{"id": i, "name": "x", "ok": True, "score": 1.5} for i in range(10_000)]}`; small body `{"name": "x", "qty": 2, "tags": ["a", "b"]}`.

    small     value_libraries 8.4 us;      stdlib encode 3.3 us;    registry encode 13.0 us
    10k rows  value_libraries 77591.8 us;  stdlib encode 7900.1 us; registry encode 84090.0 us

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/libraries.py:71-82`:

```python
        return frozenset()
    alias  = target
    target = open_alias(alias)
    if target is not alias:
        opened = (*opened, alias)
    found  = {
        base.__module__.partition(".")[0]
        for base in getattr(target, "__mro__", ())
    }
    nested = [model_libraries(each, opened) for each in get_args(target)]
    return MODEL_LIBRARIES.intersection(found).union(*nested)

```

`endpoint/src/endpoint/adapters/libraries.py:90-92`:

```python
    else:
        return model_libraries(type(value))
    return frozenset().union(*(value_libraries(item) for item in items))
```

### Context

- **Callers:** `value_libraries` is used at `endpoint/src/endpoint/adapters/libraries.py:92`, `endpoint/src/endpoint/adapters/registry.py:112`; `model_libraries` is used at `endpoint/src/endpoint/adapters/libraries.py:80`, `endpoint/src/endpoint/adapters/libraries.py:91`, `endpoint/src/endpoint/adapters/registry.py:72`. Found by searching for the name.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- adapters.libraries-03: skip plain values rather than adding a cache.
- adapters.libraries-02 and -03. Chosen: -02 first, then -03 without a cache. Why: Same speed for dictionaries, nothing kept in memory.

**The verifier's correction. It wins over the first proposal below:**

Instead of `lru_cache`, skip the plain leaves. No kept classes and no hashability trade-off; full `tests` pass. On 3.14, 10,000 rows: registry encode about 120 ms today, 49 ms with the cache, 46 ms with this. It does not speed up a long list of model instances, which the cache would. With adapters.libraries-02 applied:

    PLAIN = frozenset({str, int, float, bool, type(None)})

    if not isinstance(item, (dict, list, tuple, set, frozenset)):
        if type(item) not in PLAIN:
            found |= model_libraries(type(item))

**First proposal:**

Work each class out once.

    from functools import lru_cache

    @lru_cache(maxsize=256)
    def class_libraries(kind: type) -> frozenset[str]:
        """Return `model_libraries` of a value's class, worked out once."""
        return model_libraries(kind)

and in `value_libraries`:

    kind: type = type(value)
    return class_libraries(kind)

The local is needed: mypy rejects `class_libraries(type(value))` on an `Any` value as not `Hashable`. Tested alone: full tests, ruff, mypy and pyright pass. It does not depend on 02. If 02 is applied, the call is `found |= class_libraries(type(item))`.

**Trade-offs and behavior changes:**

After the fix: 10k rows `value_libraries` 23 ms (from 78), registry encode 31 ms (from 84); small body 2.9 us (from 8.1). The cache keeps up to 256 classes alive. A class whose metaclass defines `__eq__` without `__hash__` would raise `TypeError`; today it works. No such class is in the code or examples. No public name changes.

### Test

No behaviour changes, so the existing registry tests cover it. Recheck with the timing above.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- the cost is real; a smaller fix gets the same gain for dictionary bodies without a cache

## adapters.libraries-04: The advice tells a registry user to use the registry

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/adapters/libraries.py:52-55`. `adapter_advice`, lines 52-55
- Files: `endpoint/src/endpoint/adapters/libraries.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

From adapters.dumping-E1 (this fault). A dataclass holding a Pydantic model or msgspec struct goes to `StdlibAdapter`, because neither `model_libraries` nor `value_libraries` reads dataclass fields. The error then says to use `AdapterRegistry`, which the caller already uses. It does not say why that did not help.

### Evidence

`M` is a Pydantic model; `Box` is a dataclass with `card: object`; `B` is a dataclass with `card: M`.

    AdapterRegistry().encode(Box(M(name="a")))
      RequestEncodingError: cannot serialise Box as JSON: StdlibAdapter cannot write M; set ADAPTER = PydanticAdapter on the client, or AdapterRegistry to mix model libraries
    AdapterRegistry().decode(b'{"card":{"name":"a"}}', B)
      DefinitionError: StdlibAdapter cannot build M; set ADAPTER = PydanticAdapter on the client, or AdapterRegistry to mix model libraries

### Cause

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

### Context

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

### Fix

Say the limit in the message.

    f"AdapterRegistry to mix model libraries, which does not look "
    f"inside a dataclass"

Tested alone: full tests, ruff and mypy pass. Reading the fields instead was considered and not proposed. It needs resolved hints on every call, and it would move a whole dataclass from `StdlibAdapter` to another library. That changes dataclasses that work today, such as `card: M | None` receiving `null`.

**Trade-offs and behavior changes:**

Only the message text changes. The one test that matches it looks for `ADAPTER = <name>`, which stays. It is also shown to users of a single adapter, where the extra words are harmless. No speed effect: it runs only on failure.

### Test

`pytest.raises(..., match="inside a dataclass")` on the two calls above.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- both messages reproduced; fix and test pass, also beside adapters.dumping-01. Covers adapters.dumping-E1 (this fault)

## adapters.libraries-05: No test sends a `type` alias of a model to the registry

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/adapters/libraries.py:73`. `model_libraries`, line 73
- Files: `endpoint/tests/test_formats.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Without `open_alias`, `type Card = SomeStruct` goes to `StdlibAdapter` and fails. No test notices.

### Evidence

Mutation 13: the full suite passes with `target = alias`.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 13 | 73 | Do not open aliases | full | survived | 05 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/adapters/libraries.py:72-74`:

```python
    alias  = target
    target = open_alias(alias)
    if target is not alias:
```

### Context

- **Callers:** `model_libraries` is used at `endpoint/src/endpoint/adapters/libraries.py:80`, `endpoint/src/endpoint/adapters/libraries.py:91`, `endpoint/src/endpoint/adapters/registry.py:72`. Found by searching for the name.

### Fix

Add to `tests/test_formats.py`:

    type CardAlias = StructRef

    def test_an_alias_of_a_model_goes_to_its_library():
        assert isinstance(AdapterRegistry().adapter_for(CardAlias), MsgspecAdapter)

**Trade-offs and behavior changes:**

None for the library: a test only. Run against the unchanged module (passes) and mutation 13 (fails).

### Test

The test above.

### Verified

confirmed -- mutant 13 passes the full `tests` folder and fails the proposed test

## adapters.libraries-06: Models in a dict, tuple, set, or after the first item are not tested with the registry

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/adapters/libraries.py:86-92`. `value_libraries`, lines 86-92
- Files: `endpoint/tests/test_formats.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The registry's choice for a body is only tested with a model on its own or first in a list. Dropping the dict, tuple or set handling, or reading only the first item, passes every test. Each would make a normal request body fail.

### Evidence

Mutations 19, 20, 22, 23 and 24 survive the full suite.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 19 | 87 | Read dict keys, not values | full | survived | 06 |
| 20 | 86 | Remove the dict branch | full | survived | 06 |
| 22 | 88 | Drop `tuple` | full | survived | 06 |
| 23 | 88 | Drop `set` and `frozenset` | full | survived | 06 |
| 24 | 92 | Read the first item only | full | survived | 06 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/adapters/libraries.py:85-92`:

```python
    """Return which of `MODEL_LIBRARIES` a value's own models come from."""
    if isinstance(value, dict):
        items = list(value.values())
    elif isinstance(value, (list, tuple, set, frozenset)):
        items = list(value)
    else:
        return model_libraries(type(value))
    return frozenset().union(*(value_libraries(item) for item in items))
```

### Context

- **Callers:** `value_libraries` is used at `endpoint/src/endpoint/adapters/libraries.py:92`, `endpoint/src/endpoint/adapters/registry.py:112`. Found by searching for the name.

### Fix

Add to `tests/test_formats.py`:

    class FrozenRef(msgspec.Struct, frozen=True):
        name: str

    @pytest.mark.parametrize("value", [
        {"a": FrozenRef("x")}, (FrozenRef("x"),), {FrozenRef("x")},
        frozenset({FrozenRef("x")}), [1, FrozenRef("x")],
    ])
    def test_a_model_is_found_in_any_container(value):
        assert b'"name":"x"' in AdapterRegistry().encode(value)

**Trade-offs and behavior changes:**

None for the library: a test only. The same cases were run against the unchanged module (pass) and each of the five mutations (fail).

### Test

The test above.

### Verified

confirmed -- mutants 19, 20, 22, 23 and 24 pass the full `tests` folder and each fails the proposed test

## Considered

- adapters.dumping-E1 (now adapters.libraries-04) is real and is handled by 04, as a message fix. The registry docstring says "A type naming a Pydantic model anywhere in it". That is about the declared type, and `model_libraries` says it reads ancestry and type arguments only.
- `require_library` catches `ImportError` and says "not installed", even for a broken install. The cause is chained, so the real error is visible.
- `value_libraries` ignores dict keys. A model is not a usable JSON key.
- Other containers, such as `deque` or a non-`dict` `Mapping`, are not walked. `StdlibAdapter` cannot write them either, so they fail with `RequestEncodingError`.
- `model_libraries` is not cached on the decode path: 3.9 us per response is nothing beside a network call.
- `OWNING_ADAPTERS` and `MODEL_LIBRARIES` are in `__all__` but only used here. They are two views of one table; removing names is taste.
- A client on plain `StdlibAdapter` also ignores Pydantic aliases on a Pydantic dataclass. `docs/guides/models.md` says `StdlibAdapter` reads only `metadata={"alias": ...}`, so this is not reported. 01 is about the registry, which promises to pick the right library.

Every mutation tried is in `../original/modules/adapters.libraries.md`.

## Minor

- none

## Unproven

- none
