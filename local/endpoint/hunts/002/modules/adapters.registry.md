# Module: adapters.registry

- Stage: verified
- File: endpoint/src/endpoint/adapters/registry.py

## adapters.registry-01: A Pydantic dataclass inside a standard dataclass silently loses its aliased values

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/structure.py:143`, `build_dataclass`; `endpoint/src/endpoint/adapters/dumping.py:35`, `plain_value`
- Files: `endpoint/src/endpoint/adapters/structure.py`, `endpoint/src/endpoint/adapters/dumping.py`, `endpoint/src/endpoint/adapters/pydantic.py`, `endpoint/docs/guides/models.md`, `endpoint/tests/test_adapters.py`
- Depends: none
- After: none
- Question: Should a Pydantic dataclass held in a standard dataclass be (a) read and sent by Pydantic's rules, or (b) left alone, with a line in the models guide saying to use `PydanticAdapter` for such a model? Recommended: (a), because today an aliased value is silently replaced by its default, and it is what you chose for one on its own (adapters.libraries-01). Its cost: a class with `extra="forbid"` refuses unknown keys that are dropped today, a wrong scalar in a standard dataclass inside it is refused where it passed, and a `SecretStr` is sent as `**********` where it raised. (b) breaks nobody and leaves the silent loss.
- Note: none
- Verdict: confirmed

### Problem

A standard dataclass may hold a Pydantic one whose field has an alias. With `AdapterRegistry` or `StdlibAdapter`, the value the server sent is dropped and the field takes its default. Sending has the same fault: the Python name goes out instead of the alias.

- **Actual:** `in_cents=0` where the server sent 250, with no error. Without a default, a valid response is refused.
- **Expected:** 250. `endpoint/docs/guides/models.md` says of aliases that "a Pydantic dataclass does" send its own. A Pydantic `BaseModel` in the same place is refused with a `DefinitionError`, so nothing is lost silently there.
- **Who meets it:** someone mixing the two kinds of dataclass under `AdapterRegistry`. No example or guide does, so low, although the loss is silent.

### Evidence

```python
from dataclasses import dataclass
from pydantic import Field
from pydantic.dataclasses import dataclass as pydantic_dataclass
from endpoint import AdapterRegistry, PydanticAdapter

@pydantic_dataclass
class Price:
    in_cents: int = Field(default=0, alias="inCents")

@dataclass
class Card:
    price: Price

body = b'{"price": {"inCents": 250}}'
for adapter in (AdapterRegistry(), PydanticAdapter()):
    print(type(adapter).__name__, adapter.decode(body, Card))
    print(type(adapter).__name__, adapter.encode(Card(Price(inCents=250))))
```

```text
AdapterRegistry Card(price=Price(in_cents=0))
AdapterRegistry b'{"price": {"in_cents": 250}}'
PydanticAdapter Card(price=Price(in_cents=250))
PydanticAdapter b'{"price": {"inCents": 250}}'
```

The same on Python 3.12.10 and 3.14.3 with Pydantic 2.14.4, and on 3.12.10 with 2.4.2.

### Cause

- `model_libraries` (`endpoint/src/endpoint/adapters/libraries.py:67`) reads a type and its arguments, not a dataclass's fields. So `Card` goes to `StdlibAdapter`, as documented.
- `build_value` sends the inner class to `build_dataclass`, because `is_dataclass` is true for it (`endpoint/src/endpoint/adapters/structure.py:105`).
- `build_dataclass` looks each field up by `wire_name` (`endpoint/src/endpoint/adapters/fields.py:175`), which knows only `metadata["alias"]`. The Pydantic alias is not there, so the key is treated as unknown and dropped.
- `plain_value` (`endpoint/src/endpoint/adapters/dumping.py:35`) writes the same class by the same `wire_name`.

### Context

- **Known as:** U-12. The registry itself is right; the change is in `structure` and `dumping`.
- **Callers:** `plain_value` is the `json` hook of `StdlibAdapter.encode` (`stdlib.py:62`), and `PydanticAdapter.dump_model` falls back to it (`pydantic.py:142`). `build_dataclass` is called only by `build_value`.
- **Same fault elsewhere:** `StdlibAdapter` with a Pydantic dataclass as the declared type itself, fixed by the same change. `PydanticAdapter` is right.
- **Must keep working:** a standard subclass of a Pydantic dataclass stays on the standard path, so test `vars(kind)`, not `getattr`. `test_a_registry_leaves_a_stdlib_subclass_of_a_pydantic_dataclass` holds it. Neither module may import Pydantic.
- **Useful:** `PydanticAdapter.dump_model` (`pydantic.py:140`) already writes such a class correctly. Moving that branch into `plain_value` serves both adapters.

### Fix

Give the constructor the object as it came, since only Pydantic knows its aliases. Move the serializer branch from `dump_model` into `plain_value`.

```python
# structure.py, build_dataclass, in place of the loop over the fields
    # Only Pydantic knows the aliases of a dataclass of its own. `vars`, as a
    # stdlib subclass inherits a validator that lacks its own fields. Its
    # constructor does not know the arguments of ``Box[Card]``.
    foreign = target is kind and "__pydantic_validator__" in vars(kind)
    if foreign:
        built = dict(source)
    for spec in () if foreign else fields(kind):
        ...

# dumping.py, plain_value, first
    serializer = vars(type(value)).get("__pydantic_serializer__")
    if serializer is not None and is_dataclass(value):
        return serializer.to_python(
            value, mode="json", by_alias=True, exclude_none=True,
        )

# pydantic.py, dump_model; `partial` is then unused
        if dump is None:
            return plain_value(value)
```

Say in the models guide that this holds inside a standard dataclass too.

- **Tried:** yes, in a scratch copy. The script gives 250 and `inCents` for both adapters, also on Pydantic 2.4.2. The full suite gives the baseline counts on 3.12 and 3.14. ruff, mypy and pyright are clean.
- **Behavior changes:** aliased fields are read and sent by alias. `SecretStr` is sent as `**********`, where it raised an error. The model's own settings for unknown keys apply, so `extra="forbid"` now refuses them. A standard dataclass inside the Pydantic one is built by Pydantic too, so `"x"` for an `int` there is refused where it passed. A `BaseModel` inside it is built where it raised `DefinitionError`. A wrong value deep inside is reported at the Pydantic dataclass, in Pydantic's words, not at its own path.
- **Trade-offs:** a generic one named with its argument, such as `Box[Price]`, is still read by Python names, so an alias of `Box` itself is still lost; one of `Price` is not. In a union of dataclasses, `known_keys` still ranks this member by its Python names, so on a tie the first member is built and the aliased value is still lost, with no error; `PydanticAdapter` picks the right one.
- **Rejected:** refusing it with a `DefinitionError`, as for a `BaseModel`: that breaks a Pydantic dataclass without aliases, which works today. Teaching `wire_name` about Pydantic: it has three kinds of alias, some with several choices.

### Test

In `endpoint/tests/test_adapters.py`, beside `test_a_registry_reads_and_sends_a_pydantic_dataclass_by_alias`: a standard dataclass holding `SentByAlias`. `AdapterRegistry` and `StdlibAdapter` decode `{"held": {"cardName": "x"}}` to `card_name == "x"`, and encode it back to the same bytes. A field `Box[SentByAlias]`, with `Box` a generic Pydantic dataclass, still builds the model inside it; the existing suite does not notice when it stays a dictionary.

### Verified

- Ran the script on 3.12, 3.14, and 3.12 with Pydantic 2.4.2: the output is as shown, and with the fix both adapters give 250 and `inCents`.
- **The author's fix broke input that works today.** For a field `Box[Price]`, with `Box` a generic Pydantic dataclass, it left a plain dictionary in place of the `Price`, with no error, because the constructor does not know the argument. Added `target is kind` to the condition, tried it on all three environments, and listed what stays unfixed under **Trade-offs**.
- Ran 28 more shapes before and after: nested, in a list, in a union, with extra keys, dates, metadata aliases, a standard dataclass and a `BaseModel` inside, and a standard subclass. The differences are those under **Behavior changes**, two of which the author had missed.
- Checked with the other adapter findings, as listed under adapters.generics-01.
- U-64: removed the two lines and ran the whole suite on both Pythons. Nothing failed, as written. Minor is right, since only a subclass that nobody has could notice.
- Changed: the fix, the behavior changes, the trade-offs and the question. Low stands, as for adapters.libraries-01 in hunt 001: the loss is silent, but no caller, example or guide holds one inside the other.

## Checked

- Every problem looked at here became a finding or proved wrong.
