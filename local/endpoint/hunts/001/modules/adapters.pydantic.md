# Module: adapters.pydantic

- Stage: verified
- File: endpoint/src/endpoint/adapters/pydantic.py

## adapters.pydantic-01: A union is validated in the order another union was first seen in

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/pydantic.py:43-53`. `PydanticAdapter.adapter_for`, lines 43-53
- Files: `endpoint/src/endpoint/adapters/pydantic.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The cache is keyed by the type itself. `A | B == B | A`, also inside `list[...]` and `dict[...]`, but Pydantic breaks ties by order. So the second spelling reuses the first one's `TypeAdapter`. A client with `Card | Token` on one operation and `Token | Card` on another gets the wrong class. Which one is wrong depends on which ran first. There is no error.

### Evidence

Same output on 3.12 and 3.14 (pydantic 2.14.4). The first line was also reproduced on pydantic 2.4.2.

    from pydantic import BaseModel
    from endpoint import PydanticAdapter
    class A(BaseModel): x: int
    class B(BaseModel):
        x: int
        y: int = 0
    a = PydanticAdapter()
    a.decode(b'{"x":1}', A | B)
    a.decode(b'{"x":1}', B | A)                  # A(x=1); a new adapter gives B(x=1, y=0)
    a.decode(b'[{"x":1}]', list[B | A])          # same effect after list[A | B]
    a.decode(b'{"a":"1"}', dict[str, float | int])  # after dict[str, int | float]: {'a': 1}, not {'a': 1.0}

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/pydantic.py:42-54`:

```python

    def adapter_for(self, target: Any) -> Any:
        """Return the cached ``TypeAdapter`` for one target type."""
        try:
            cached = self.cache.get(target)
        except TypeError:
            return self.type_adapter(target)

        if cached is None:
            cached = self.type_adapter(target)
            self.cache[target] = cached
        return cached

```

### Context

- **Callers:** `PydanticAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_references.py`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Severity only; the fix as written works (alone: 1604 passed). It needs both orders of one union on one adapter and an input that ties, and no example does that. `typing.List[A | B]` and `List[B | A]` are one cached object, as `Annotated` is, so no key can part them. Cost measured again on 3.14: `list[A]` 3.0 to 6.2 us, `list[A | B | None]` 3.8 to 9.1 us.

**First proposal:**

Key the cache by the type and the order of its arguments:

    from typing import TYPE_CHECKING, get_args

        try:
            key    = member_order(target)
            cached = self.cache.get(key)
        except TypeError:
            return self.type_adapter(target)

        if cached is None:
            cached = self.type_adapter(target)
            self.cache[key] = cached
        return cached

    def member_order(target: Any) -> Any:
        """Return a cache key that keeps the order of a type's arguments.

        ``A | B`` equals ``B | A``, but the two validate differently.
        """
        args = get_args(target)
        if not args:
            return target
        return (target, *map(member_order, args))

**Trade-offs and behavior changes:**

- It runs on every decode. Microseconds per `decode` on 3.14, before and after: one model 1.72 to 2.4; `list[A]` 2.16 to 4.0; `list[A | B | None]` 2.54 to 6.0; `Annotated[int, Field(gt=0)]` 1.16 to 2.45. 3.12 is alike. `repr(target)` as the key was tried and rejected: the `Annotated` case cost 13 us.
- `Callable[[int], str]` is no longer cached, because its arguments hold a list. It is not a response type. Other targets tried (recursive alias, generic model, `tuple[int, ...]`, `Literal`, `Any`, `type[int]`, unhashable `Annotated`) behave as before.
- Python itself caches `Annotated[...]`, so `Annotated[int | str, F]` and `Annotated[str | int, F]` with the same `F` can still be one object. No library key can change that.
- Full `tests`: 1603 passed, 1 skipped. ruff, mypy and pyright are clean.

### Test

def test_union_order_is_kept():          # Narrow has x; Wide has x and y = 0
        adapter = PydanticAdapter()
        adapter.decode(b'{"x": 1}', Narrow | Wide)
        assert type(adapter.decode(b'{"x": 1}', Wide | Narrow)) is Wide

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- reproduced on 3.12, 3.14 and pydantic 2.4.2, also for two models with the same fields; rare, so low Severity was medium when first reported.

## adapters.pydantic-02: A Pydantic dataclass is sent without its aliases

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/pydantic.py:108-113`. `PydanticAdapter.dump_model`, lines 108-113
- Files: `endpoint/src/endpoint/adapters/pydantic.py`, `endpoint/docs/guides/models.md`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: Send Pydantic dataclasses the way Pydantic models are sent? Recommended: Yes. Aliases are dropped today and a default can replace the value. As with models, a `SecretStr` field would then be sent as `**********`, where today it raises an error.
- Note: none

### Problem

Elsewhere entry adapters.dumping-E2 (this fault); confirmed. A Pydantic dataclass has no `model_dump`, so it goes to `plain_value`, which knows only `metadata["alias"]`. An alias set with `Field(alias=...)` is read on decode and not written on send. The API gets the Python name, with no error. `encode` promises "by alias where one is set". A `field_serializer` on such a class is also ignored. With adapters.libraries-01, `AdapterRegistry` clients reach this too.

### Evidence

Same output on 3.12 and 3.14.

    @pydantic.dataclasses.dataclass
    class PD: card_name: str = pydantic.Field(alias="cardName")
    a = PydanticAdapter()
    sent = a.encode(a.decode(b'{"cardName":"x"}', PD))   # b'{"card_name": "x"}'
    a.decode(sent, PD)   # ResponseValidationError: cardName Field required

A stdlib dataclass with `Annotated[str, pydantic.Field(alias="cardName")]` behaves the same way.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/pydantic.py:107-113`:

```python

    def dump_model(self, value: Any) -> Any:
        """Return one object `json` cannot write as plain values."""
        dump = getattr(value, "model_dump", None)
        if dump is not None:
            return dump(mode="json", by_alias=True, exclude_none=True)
        return plain_value(value)
```

### Context

- **Callers:** `PydanticAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.dumping-E2, below.
- **Related findings:** adapters.libraries-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_references.py`.

**adapters.dumping-E2, seen from `adapters.dumping`: PydanticAdapter drops pydantic aliases when it sends a dataclass**

A dataclass has no `model_dump`, so `dump_model` hands it to `plain_value`, which knows only `metadata["alias"]`. An alias set with `pydantic.Field(alias=...)` is read when decoding but not when sending. The API gets the Python name and the caller sees no error. `encode` promises "by alias where one is set". This holds for a `pydantic.dataclasses` dataclass and for a stdlib dataclass with `Annotated[str, pydantic.Field(alias=...)]`.

Verdict: revised -- covered by adapters.pydantic-02; medium has no caller, so low

Script (same output on 3.12 and 3.14, pydantic 2.14):

    import pydantic, pydantic.dataclasses
    from endpoint import PydanticAdapter
    @pydantic.dataclasses.dataclass
    class PD: card_name: str = pydantic.Field(alias="cardName")
    a = PydanticAdapter()
    sent = a.encode(a.decode(b'{"cardName":"x"}', PD)); print(sent)
    a.decode(sent, PD)

    b'{"card_name": "x"}'
    ResponseValidationError: ... 1 validation error for PD  cardName  Field required

### Fix

**Decided when all findings were combined. This wins over the rest:**

- adapters.pydantic-02 and adapters.libraries-01 only work together.

**The verifier's correction. It wins over the first proposal below:**

Trade-off, also seen old against new: a `SecretStr` field was an encoding error and is now sent as `**********`; `Field(exclude=True)` fields are no longer sent; `computed_field` values are now sent; a stdlib dataclass held in an `Any` field now sends its `None` fields as `null`. The first three match what a `BaseModel` does today. Shared cause with adapters.libraries-01: Pydantic is recognised by `model_dump` or by the module of a base class, and a Pydantic dataclass has neither. This finding owns `dump_model` (and adapters.dumping-E2 (this fault)); adapters.libraries-01 owns the routing. The registry sends aliases only with both (checked together).

**First proposal:**

After the `model_dump` branch:

    # A Pydantic dataclass, whose aliases only Pydantic knows.
    if "__pydantic_serializer__" in vars(type(value)):
        return self.adapter_for(type(value)).dump_python(
            value, mode="json", by_alias=True, exclude_none=True,
        )

`vars` leaves a stdlib subclass of a Pydantic dataclass on the old path. The fix does not cover a stdlib dataclass with an `Annotated` alias. Add one line to `docs/guides/models.md`: use a Pydantic dataclass or `metadata={"alias": ...}` to send an alias.

**Trade-offs and behavior changes:**

Pydantic now writes these classes, so output differs from today:
- `field_serializer` and other Pydantic serializers now apply.
- `bytes` (UTF-8 only) and `timedelta` fields now work; they raised before. 2.4.2 writes `"PT90S"` and 2.14.4 writes `"PT1M30S"`.
- A stdlib dataclass with a metadata alias held in an `Any` field is written by its Python name (`{"card": "c"}`, was `{"Card": "c"}`). One held in a field typed as that class keeps the alias.
- On 2.14.4, `inf` in an `Any` field becomes `null` (was `Infinity`). A typed `float` field is unchanged.
- On 2.4.2, an `init=False` field is no longer sent.
- Error message text differs.
- Encoding 10,000 stdlib dataclasses went from 16-17 ms to 17.5-18 ms (one extra check each). Pydantic dataclasses: 16.5 to 17 ms.
- Full `tests`: 1603 passed, 1 skipped. ruff and mypy clean. The test below passes on 2.4.2 and 2.14.4.

### Test

def test_a_pydantic_dataclass_is_sent_by_alias():
        assert PydanticAdapter().encode(Named(cardName="x")) == b'{"cardName": "x"}'

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- reproduced on 3.12 and 3.14 and the fix works; no example or doc uses a Pydantic dataclass, and the trade-off misses changes Severity was medium when first reported.

## adapters.pydantic-03: A type Pydantic cannot build raises a raw Pydantic error

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/adapters/pydantic.py:67-79`, `endpoint/src/endpoint/adapters/pydantic.py:86-91`. `decode` lines 67-79 and `convert` lines 86-91
- Files: `endpoint/src/endpoint/adapters/pydantic.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

A plain class, a msgspec struct or an unresolved forward reference as the response type raises `pydantic.errors.*` after the request was sent. `except EndpointError` misses it. `StdlibAdapter` turns the same mistakes into Endpoint errors and names the right adapter.

### Evidence

On 3.14 and 3.12:

    PydanticAdapter().decode(b'{}', Plain)         # PydanticSchemaGenerationError
    PydanticAdapter().decode(b'{"id":1}', Coin)    # msgspec struct: the same
    PydanticAdapter().decode(b'{}', list["Nope"])  # PydanticUserError; on 2.4.2 PydanticUndefinedAnnotation

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/pydantic.py:66-80`:

```python

        try:
            return self.adapter_for(target).validate_json(content)
        except ValidationError as exc:
            # A located one is a `Json` field: the body itself did parse.
            if any(
                error["type"] == "json_invalid" and not error["loc"]
                for error in exc.errors()
            ):
                raise ResponseDecodingError(
                    f"response body is not valid JSON: {exc}",
                ) from exc
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc
```

`endpoint/src/endpoint/adapters/pydantic.py:85-92`:

```python

        try:
            return self.adapter_for(target).validate_python(value)
        except ValidationError as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

```

### Context

- **Callers:** `PydanticAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.msgspec-E2, below.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_references.py`.

**adapters.msgspec-E2, seen from `adapters.msgspec`: `PydanticAdapter` lets `PydanticSchemaGenerationError` escape**

For a type Pydantic cannot build, `decode` and `convert` raise Pydantic's own error, so `except EndpointError` misses it. `StdlibAdapter` raises `DefinitionError`.

Verdict: confirmed -- covered by adapters.pydantic-03 (`PydanticSchemaGenerationError` is a `PydanticUserError`)

With `class C: pass`, `PydanticAdapter().decode(b'{}', C)` and `.convert({}, C)` both raise `pydantic.errors.PydanticSchemaGenerationError`.

### Fix

In both `decode` and `convert`, import `PydanticUserError` and `PydanticUndefinedAnnotation` from `pydantic`, import `DefinitionError`, and add before `except ValidationError`:

    except (PydanticUserError, PydanticUndefinedAnnotation) as exc:
        raise DefinitionError(
            f"PydanticAdapter cannot build {target!r}: {exc}",
        ) from exc

`PydanticUndefinedAnnotation` is not a subclass of `PydanticUserError`, so both are needed.

**Trade-offs and behavior changes:**

Code that catches the Pydantic class directly would stop matching; it stays as `__cause__`. A `PydanticUserError` raised inside a user's validator is renamed too. Good inputs are unaffected: only `except` clauses are added. Full `tests`: 1603 passed, 1 skipped; ruff, mypy and pyright clean.

### Test

@pytest.mark.parametrize("target", [Plain, list["Nope"]])
    def test_an_unbuildable_type_is_a_definition_error(target):
        with pytest.raises(DefinitionError):
            PydanticAdapter().decode(b"{}", target)
        with pytest.raises(DefinitionError):
            PydanticAdapter().convert({}, target)

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- all three raise raw on 3.12 and 3.14; the fix and test pass, also on pydantic 2.4.2; covers adapters.msgspec-E2 (this fault)

## adapters.pydantic-04: Bad text inside a top-level `Json` is reported as a body that is not JSON

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/pydantic.py:70-77`. `decode`, lines 70-77
- Files: `endpoint/src/endpoint/adapters/pydantic.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

For the target `pydantic.Json` (or `Json | None`), a valid body such as `"{bad"` raises `ResponseDecodingError`, "response body is not valid JSON". The body is valid JSON. The comment on line 70 says this case should be a validation error, but the inner error has no location here.

### Evidence

On 2.4.2 and 2.14.4:

    PydanticAdapter().decode(b'"{bad"', pydantic.Json)   # ResponseDecodingError
    # errors()[0]: type json_invalid, loc (), input is a str
    # for a body that really is bad (b'{bad'), input is bytes

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/pydantic.py:69-78`:

```python
        except ValidationError as exc:
            # A located one is a `Json` field: the body itself did parse.
            if any(
                error["type"] == "json_invalid" and not error["loc"]
                for error in exc.errors()
            ):
                raise ResponseDecodingError(
                    f"response body is not valid JSON: {exc}",
                ) from exc
            raise ResponseValidationError(
```

### Context

- **Callers:** `PydanticAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_references.py`.

### Fix

Add to the condition:

    error["type"] == "json_invalid" and not error["loc"]
    # A top-level `Json` is unlocated too, but reads text.
    and isinstance(error["input"], bytes)

**Trade-offs and behavior changes:**

Only the class of this one error changes. Invalid, truncated, non-UTF-8, blank and BOM-prefixed bodies all report `input` as bytes on both versions, so they stay decoding errors. Full `tests`: 1603 passed, 1 skipped; ruff, mypy and pyright clean.

### Test

def test_bad_text_in_a_top_level_json_is_not_a_bad_body():
        with pytest.raises(ResponseValidationError):
            PydanticAdapter().decode(b'"{bad"', pydantic.Json)

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- `input` is `str` for the top-level `Json` and `bytes` for a bad body, on 2.4.2 and 2.14.4

## adapters.pydantic-05: NaN and infinity are sent as invalid JSON

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/pydantic.py:102`. `encode`, line 102
- Files: `endpoint/src/endpoint/adapters/pydantic.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: Should every adapter refuse NaN and infinity? Recommended: Yes. `encode` already promises valid JSON, and msgspec silently sends `null`. It breaks a server that accepts the bare words, and msgspec bodies that contain a null encode about ten times slower.
- Note: none

### Problem

Elsewhere entry adapters.base-E1 (now adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01); confirmed for this adapter. `encode` writes the bare words `NaN` and `Infinity`, for plain values and for model fields. That is not JSON (RFC 8259, section 6). The protocol says `RequestEncodingError` is raised for what JSON cannot carry.

### Evidence

On 3.12 and 3.14:

    PydanticAdapter().encode({"a": float("nan")})   # b'{"a": NaN}'
    class F(BaseModel): a: float
    PydanticAdapter().encode(F(a=float("inf")))     # b'{"a": Infinity}'

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/pydantic.py:101-103`:

```python
        try:
            return json.dumps(value, default=self.dump_model).encode("utf-8")
        except (TypeError, ValueError) as exc:
```

### Context

- **Callers:** `PydanticAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.base-E1, adapters.stdlib-E1, below.
- **Related findings:** adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_references.py`.

**adapters.base-E1, seen from `adapters.base`: A NaN or infinite float is sent as invalid JSON, or silently as null**

`ResponseAdapter.encode` says it raises `RequestEncodingError` if the value holds something JSON cannot carry. JSON has no NaN or Infinity (RFC 8259, section 6). The stdlib, dictionary and Pydantic adapters write the bare words `NaN` and `Infinity`, so the server gets a body that is not JSON. The msgspec adapter writes `null`, so a computed value is changed with no error. Any caller who sends a computed float meets this. `AdapterRegistry` passes it through.

Verdict: revised -- reproduced for all adapters on 3.12 and 3.14; severity settled

Verifier's note: Low for every adapter (adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01, adapters.base-E1 (now adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01)): brief.md gives medium or high only with a real caller, an example client or a named API, and no example sends a float in a JSON body; NaN also needs a caller whose own computation already failed. msgspec writing null is the only silent form and is still low. One policy for all: refuse, as `ResponseAdapter.encode` already documents.

run with `PYTHONPATH=snapshot/src`, same output on 3.12 and 3.14 for the adapter calls (the client script was run on 3.14):
```python
from endpoint import Client, StdlibAdapter, MsgspecAdapter
from endpoint.testing import MockTransport, Route

class Api(Client):
    HOST = "https://api.example.com"

for kind in (StdlibAdapter, MsgspecAdapter):
    t = MockTransport([Route.json("POST", "/x", {})])
    Api(transport=t, adapter=kind()).request("POST", "/x", dict, body={"price": float("nan")})
    print(kind.__name__, t.last.content)
```
```
StdlibAdapter b'{"price": NaN}'
MsgspecAdapter b'{"price":null}'
```
`DictAdapter().encode({"x": float("inf")})`, `PydanticAdapter()` and `AdapterRegistry()` give `b'{"x": Infinity}'`. A likely fix for the three `json.dumps` calls is `allow_nan=False`, since their `except ValueError` already raises `RequestEncodingError` (not tested here). msgspec needs its own check or a documented exception.

**adapters.stdlib-E1, seen from `adapters.stdlib`: `PydanticAdapter.encode` writes NaN and lets `RecursionError` escape**

The `adapters.pydantic` part of adapters.base-E1 (now adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01), adapters.base-E2 (now adapters.pydantic-06, adapters.stdlib-02, adapters.dictionary-02) and errors.request-E2 (now adapters.stdlib-02, adapters.dictionary-02, adapters.pydantic-06), which are filed under `adapters.stdlib`. Its `encode` has the same `json.dumps` call and `except (TypeError, ValueError)`. The fixes of adapters.stdlib-01 and -02 apply to its lines (not tested there).

Verdict: confirmed -- covered by adapters.pydantic-05 (NaN) and adapters.pydantic-06 (`RecursionError`)

Run on 3.12 and 3.14:

    from endpoint import PydanticAdapter
    a = PydanticAdapter()
    print(a.encode({"x": float("nan")}))
    deep = []
    for _ in range(100_000):
        deep = [deep]
    a.encode(deep)

Output: `b'{"x": NaN}'`, then `RecursionError`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Low for every adapter (adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01, adapters.base-E1 (now adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01)): brief.md gives medium or high only with a real caller, an example client or a named API, and no example sends a float in a JSON body; NaN also needs a caller whose own computation already failed. msgspec writing null is the only silent form and is still low. One policy for all: refuse, as `ResponseAdapter.encode` already documents. Trade-off to add: `engine.bodies.to_builtins` goes through `encode`, so a form or multipart body holding NaN is refused too (run: today `{"price": NaN}`, after the fix `RequestEncodingError`).

**First proposal:**

return json.dumps(
        value, default=self.dump_model, allow_nan=False,
    ).encode("utf-8")

**Trade-offs and behavior changes:**

A call that sends NaN or infinity now raises, including a NaN dictionary key and a model with `ser_json_inf_nan="constants"`. A server that accepts these words would stop working. `Decimal("NaN")` is still sent as `"NaN"`. It does not reach a value Pydantic already turned into `null` (see 02). No measurable speed change. Full `tests`: 1603 passed, 1 skipped; ruff, mypy and pyright clean.

### Test

@pytest.mark.parametrize("value", [math.nan, math.inf])
    def test_a_number_json_lacks_is_refused(value):
        with pytest.raises(RequestEncodingError):
            PydanticAdapter().encode({"a": value})

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- reproduced; severity settled for all adapters and the trade-off misses the form path Severity was medium when first reported.

## adapters.pydantic-06: A very deeply nested request body raises a bare `RecursionError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/pydantic.py:103`. `encode`, line 103
- Files: `endpoint/src/endpoint/adapters/pydantic.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Elsewhere entries adapters.base-E2 (now adapters.stdlib-02, adapters.dictionary-02) and errors.request-E2 (now adapters.stdlib-02, adapters.dictionary-02); confirmed for this adapter, on the request side. Decoding is already covered: a deeply nested response raises `ResponseDecodingError`.

### Evidence

On 3.12 and 3.14:

    deep = []
    for _ in range(100000): deep = [deep]
    PydanticAdapter().encode(deep)   # RecursionError

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/pydantic.py:102-104`:

```python
            return json.dumps(value, default=self.dump_model).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise RequestEncodingError(
```

### Context

- **Callers:** `PydanticAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.base-E2, adapters.stdlib-E1, errors.request-E2, below.
- **Related findings:** adapters.stdlib-02, adapters.dictionary-02.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_references.py`.

**adapters.base-E2, seen from `adapters.base`: A very deeply nested request body raises a bare `RecursionError`**

`encode` in these three adapters catches `TypeError` and `ValueError` only. A deeply nested value raises `RecursionError`, not `RequestEncodingError`. `MsgspecAdapter.encode` already catches it. This is the request side; errors.request-E2 (now adapters.stdlib-02, adapters.dictionary-02) is the response side.

Verdict: confirmed -- reproduced on 3.12 and 3.14 for stdlib, dictionary and Pydantic; msgspec already maps it

run on 3.12 and 3.14:
```python
from endpoint import StdlibAdapter
deep = []
for _ in range(100000): deep = [deep]
StdlibAdapter().encode(deep)   # RecursionError
```
`Client.request(..., body=deep)` also ends in `RecursionError` (3.14). `DictAdapter`, `PydanticAdapter` and `AdapterRegistry` do the same; `MsgspecAdapter` raises `RequestEncodingError`.

**adapters.stdlib-E1, seen from `adapters.stdlib`: `PydanticAdapter.encode` writes NaN and lets `RecursionError` escape**

The `adapters.pydantic` part of adapters.base-E1 (now adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01), adapters.base-E2 (now adapters.stdlib-02, adapters.dictionary-02) and errors.request-E2 (now adapters.stdlib-02, adapters.dictionary-02), which are filed under `adapters.stdlib`. Its `encode` has the same `json.dumps` call and `except (TypeError, ValueError)`. The fixes of adapters.stdlib-01 and -02 apply to its lines (not tested there).

Verdict: confirmed -- covered by adapters.pydantic-05 (NaN) and adapters.pydantic-06 (`RecursionError`)

Run on 3.12 and 3.14:

    from endpoint import PydanticAdapter
    a = PydanticAdapter()
    print(a.encode({"x": float("nan")}))
    deep = []
    for _ in range(100_000):
        deep = [deep]
    a.encode(deep)

Output: `b'{"x": NaN}'`, then `RecursionError`.

**errors.request-E2, seen from `errors.request`: A very deeply nested JSON body raises a bare `RecursionError`**

`encode` catches `TypeError` and `ValueError` only. A body nested too deeply for `json.dumps` escapes as `RecursionError`, not `RequestEncodingError`, so `except EndpointError` misses it. `adapters.msgspec` line 78 already catches `RecursionError`.

Verdict: confirmed -- reproduced on 3.12 and 3.14 for the standard library and Pydantic adapters; `MsgspecAdapter` raises `RequestEncodingError`; already covered

Script, output `builtins RecursionError` on 3.12 and 3.14 (stdlib adapter; the other two were read, not run):

    import httpx2
    from endpoint import Client
    from endpoint.transports import HTTPXTransport

    class Api(Client):
        HOST = "https://api.test"

    api = Api(transport=HTTPXTransport(client=httpx2.Client(transport=httpx2.MockTransport(lambda r: httpx2.Response(200, json={})))))
    body = []
    for _ in range(100_000):
        body = [body]
    try:
        api.request("POST", "/x", dict, body=body)
    except Exception as exc:
        print(type(exc).__module__, type(exc).__name__)

### Fix

except (TypeError, ValueError, RecursionError) as exc:

**Trade-offs and behavior changes:**

`except RecursionError` around `encode` would stop matching; the original is `__cause__`. Successful calls run the same code. Full `tests`: 1603 passed, 1 skipped; ruff, mypy and pyright clean.

### Test

def test_a_body_too_deep_to_write_is_an_encoding_error():
        deep = []
        for _ in range(100000):
            deep = [deep]
        with pytest.raises(RequestEncodingError):
            PydanticAdapter().encode(deep)

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.12 and 3.14; the fix alone passes. Same cause as adapters.base-E2 (now adapters.stdlib-02, adapters.dictionary-02), adapters.stdlib-02 and adapters.dictionary-02

## adapters.pydantic-07: No test checks coercion, the error cause, caching or non-model values

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/adapters/pydantic.py:41-53`, `endpoint/src/endpoint/adapters/pydantic.py:68`, `endpoint/src/endpoint/adapters/pydantic.py:79`, `endpoint/src/endpoint/adapters/pydantic.py:91`, `endpoint/src/endpoint/adapters/pydantic.py:111-113`. lines 41-53, 68, 79, 91, 111-113
- Files: `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

These promises can break while the suite passes: JSON coercion ("Fully, with coercion"), `__cause__` on validation errors, caching per type, a model written in JSON mode, and a date or dataclass in a body from a `PydanticAdapter` client. The code is correct today.

### Evidence

Mutations 2, 3, 10, 11, 20, 21 and 23 survived the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 2 | 52 | Never store in the cache | all | survived | adapters.pydantic-07 |
| 3 | 46 | Never read the cache | all | survived | adapters.pydantic-07 |
| 10 | 68 | `validate_json` strict | all | survived | adapters.pydantic-07 |
| 11 | 79 | `decode` validation error `from None` | all | survived | adapters.pydantic-07 |
| 20 | 112 | `mode="python"` | all | survived | adapters.pydantic-07 |
| 21 | 113 | No `plain_value` fallback | all | survived | adapters.pydantic-07 |
| 23 | 91 | `convert` validation error `from None` | all | survived | adapters.pydantic-07 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/adapters/pydantic.py:40-54`:

```python
        self.type_adapter = TypeAdapter
        self.cache: dict[Any, Any] = {}

    def adapter_for(self, target: Any) -> Any:
        """Return the cached ``TypeAdapter`` for one target type."""
        try:
            cached = self.cache.get(target)
        except TypeError:
            return self.type_adapter(target)

        if cached is None:
            cached = self.type_adapter(target)
            self.cache[target] = cached
        return cached

```

`endpoint/src/endpoint/adapters/pydantic.py:67-69`:

```python
        try:
            return self.adapter_for(target).validate_json(content)
        except ValidationError as exc:
```

`endpoint/src/endpoint/adapters/pydantic.py:78-80`:

```python
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc
```

`endpoint/src/endpoint/adapters/pydantic.py:90-92`:

```python
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

```

`endpoint/src/endpoint/adapters/pydantic.py:110-113`:

```python
        dump = getattr(value, "model_dump", None)
        if dump is not None:
            return dump(mode="json", by_alias=True, exclude_none=True)
        return plain_value(value)
```

### Context

- **Callers:** not searched: the finding names no single function or class.

### Fix

No source change. Add the test below.

**Trade-offs and behavior changes:**

One more test. It passes on the current code and fails for each of the seven mutants.

### Test

class Sent(pydantic.BaseModel):
        at: datetime.date
        raw: bytes = b"ab"

    def test_the_promises_of_the_pydantic_adapter():
        adapter = PydanticAdapter()
        assert adapter.decode(b'"3"', int) == 3
        for call in (lambda: adapter.decode(b'"a"', int),
                     lambda: adapter.convert("a", int)):
            with pytest.raises(ResponseValidationError) as caught:
                call()
            assert isinstance(caught.value.__cause__, pydantic.ValidationError)
        assert adapter.adapter_for(list[int]) is adapter.adapter_for(list[int])

        @dataclasses.dataclass
        class Box:
            at: datetime.date

        day = datetime.date(2026, 1, 2)
        assert adapter.encode(Sent(at=day)) == b'{"at": "2026-01-02", "raw": "ab"}'
        for value in (Box(day), {"at": day}):
            assert adapter.encode(value) == b'{"at": "2026-01-02"}'

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- mutants 2, 3, 10, 11, 20, 21 and 23 pass the full `tests` folder and each fails the proposed test

## adapters.pydantic-08: `PydanticAdapter` refuses a byte order mark when a type is declared

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/pydantic.py:55-80`. `PydanticAdapter.decode`
- Files: `endpoint/src/endpoint/adapters/pydantic.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Same gap as adapters.msgspec-05. `decode` with a type refuses the body that `decode` with `None`, `StdlibAdapter` and `DictAdapter` accept.

### Evidence

`PydanticAdapter().decode(b'\xef\xbb\xbf[1]', list)` raises `ResponseDecodingError` ("Invalid JSON: expected value at line 1 column 1"). With target `None` it gives `[1]`. msgspec 0.23 venvs, 3.12 and 3.14.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/pydantic.py:54-81`:

```python

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` validated against `target`.

        The Pydantic error stays available as ``__cause__``.
        """
        if not content:
            return None
        if target is None:
            return parse_json(content)

        from pydantic import ValidationError

        try:
            return self.adapter_for(target).validate_json(content)
        except ValidationError as exc:
            # A located one is a `Json` field: the body itself did parse.
            if any(
                error["type"] == "json_invalid" and not error["loc"]
                for error in exc.errors()
            ):
                raise ResponseDecodingError(
                    f"response body is not valid JSON: {exc}",
                ) from exc
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

```

### Context

- **Callers:** `PydanticAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Related findings:** adapters.msgspec-05.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_references.py`.

### Fix

**The verifier's correction. It wins over the first proposal:**

Fix, in `adapters/pydantic.py` (alone: 1604 passed, also passes on 2.4.2): add `from codecs import BOM_UTF8`, and in `decode` after the `target is None` branch:

    if content[:3] == BOM_UTF8:
        content = content[3:]

Test: `PydanticAdapter().decode(b"\xef\xbb\xbf[1]", list[int]) == [1]`, fails today. This also answers the pydantic half of adapters.parsing-E1 (now adapters.msgspec-05). UTF-16, in that entry, should stay refused by both: RFC 8259 requires UTF-8.

### Test

See the correction or evidence above for the test, if one was written.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- no finding in adapters.pydantic covers it; reproduced on 3.12, 3.14 and pydantic 2.4.2

First reported as adapters.msgspec-E1, from `adapters.msgspec`.

## Considered

- `exclude_none=True` drops `None` model fields but keeps `None` values in a dict inside a model. So the docstring is right on 2.4.2 and 2.14.4.
- An unhashable target builds a new `TypeAdapter` on every call. It is the only safe choice, and it is rare.
- A `Field(...)` object written inline in each `client.request` call gives a new cache key each time, so the cache grows. Operations evaluate their annotations once. Only repeated inline use would matter, and I found no caller that does it.
- The cache has no lock. A race only builds the same adapter twice.
- `decode` with `target=None` parses with the standard library, as the other adapters do.
- Exceptions other than `ValueError` or `AssertionError` from a user's validator pass through unwrapped. That is Pydantic's documented behaviour for validators.
- `require_library` checks that `pydantic` imports, not its version. The extra pins `>=2.4.2`.
- `bytes` given to `encode` are sent unchanged, as in every adapter.
- `Any` for targets and results is needed: a target can be any type expression.
- adapters.dumping-E2 (now adapters.pydantic-02) is adapters.pydantic-02. adapters.base-E1 (now adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01) is 05. adapters.base-E2 (now adapters.pydantic-06, adapters.stdlib-02, adapters.dictionary-02) and errors.request-E2 (now adapters.stdlib-02, adapters.dictionary-02, adapters.pydantic-06) are 06. All hold for this adapter.

Every mutation tried is in `../original/modules/adapters.pydantic.md`.

## Minor

- none

## Unproven

- none
