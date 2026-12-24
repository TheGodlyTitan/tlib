# Module: adapters.msgspec

- Stage: verified
- File: endpoint/src/endpoint/adapters/msgspec.py

## adapters.msgspec-01: A body that is not UTF-8 raises a bare `UnicodeDecodeError` on msgspec below 0.23

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/msgspec.py:53`. `MsgspecAdapter.decode`, line 53
- Files: `endpoint/src/endpoint/adapters/msgspec.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`ResponseAdapter.decode` says a body that is not JSON raises `ResponseDecodingError`, and the errors guide says every exception derives from `EndpointError`. msgspec 0.18.4 to 0.22.0 raise `UnicodeDecodeError` for a bad byte inside a string. It is a `ValueError`, not a `msgspec.DecodeError`, so it escapes. A server that labels Latin-1 as JSON meets this, for example through the Stripe or FRED example. `pyproject.toml` allows these versions and `docs/compatibility.md` lists two of them as tested. msgspec 0.23.0 does not have the problem.

### Evidence

A client run on msgspec 0.18.4:

    from __future__ import annotations
    import msgspec
    from endpoint import Client, MsgspecAdapter, EndpointError
    from endpoint.testing import MockTransport, Route

    class Customer(msgspec.Struct):
        id: str

    class Api(Client):
        HOST = "https://api.test"
        ADAPTER = MsgspecAdapter

    t = MockTransport([Route("GET", "/c", 200, b'{"id":"\xff"}', {"Content-Type": "application/json"})])
    try:
        Api(transport=t).request("GET", "/c", Customer)
    except EndpointError as e:
        print("Endpoint:", type(e).__name__)
    except Exception as e:
        print("RAW:", type(e).__name__, e)

Output: `RAW: UnicodeDecodeError 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte`. `MsgspecAdapter().decode(b'"\xff"', str)` raises `UnicodeDecodeError` on 0.18.4, 0.19.0, 0.20.0, 0.21.0 and 0.22.0, and `ResponseDecodingError` on 0.23.0.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/msgspec.py:52-54`:

```python
            ) from exc
        except (msgspec.DecodeError, RecursionError) as exc:
            raise ResponseDecodingError(
```

### Context

- **Callers:** `MsgspecAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_failures.py`, `endpoint/tests/test_generics.py`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Severity only; rare by brief.md's scale. The fix and test hold: the test fails unfixed on 0.18.4, and the combined copy passes on 0.18.4.

**First proposal:**

except (msgspec.DecodeError, UnicodeDecodeError, RecursionError) as exc:

**Trade-offs and behavior changes:**

The only difference is the class raised for such a body on old msgspec. Code that catches `UnicodeDecodeError` or `ValueError` there would miss it. Full `tests`: 1603 passed on msgspec 0.23, 1601 passed and 3 skipped on 0.18.4; ruff and mypy pass. No cost on success.

### Test

`decode(b'{"page": "\xff"}', dict)` raises `ResponseDecodingError`. It fails today on 0.18.4 and passes with the fix. The oldest-version CI job (`msgspec==0.18.4`) runs it.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- reproduced on 0.18.4 and 0.22.0 (3.12); it needs an old msgspec and a server sending bad UTF-8, so low Severity was medium when first reported.

## adapters.msgspec-02: A type msgspec cannot build raises a raw `TypeError` or `NameError` after the request

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/msgspec.py:47-56`, `endpoint/src/endpoint/adapters/msgspec.py:62-67`. `MsgspecAdapter.decode` lines 47-56 and `convert` lines 62-67
- Files: `endpoint/src/endpoint/adapters/msgspec.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

msgspec raises `TypeError` for a type it cannot build, such as two untagged structs in a union, and `NameError` for an annotation that names nothing. Both escape as they are, so `except EndpointError` misses them. `StdlibAdapter` raises `DefinitionError` for both cases (`test_an_annotation_that_names_nothing_is_a_definition_error`). The union is a real case: `examples/stripe/client.py` chooses between `Customer` and `Deleted` by hand because msgspec cannot read `Customer | Deleted`. That limit is known; the error class is not.

### Evidence

The script of adapters.msgspec-01 with these models and bodies, on msgspec 0.18.4 and 0.23.0:

    class Deleted(msgspec.Struct):
        id: str
    class Broken(msgspec.Struct):
        x: "Missing"
    # request("GET", "/c", Customer | Deleted), body b'{"id":"a"}'
    # request("GET", "/c", Broken),             body b'{"x":1}'

Output:

    RAW: TypeError If a type union contains multiple Struct types, all Struct types must be tagged ...
    RAW: NameError name 'Missing' is not defined

One request had been sent in each case. `convert({}, A | B)` raises the same `TypeError`. `list[int] | list[str]` and a union of two dataclasses do too.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/msgspec.py:46-57`:

```python

        try:
            return msgspec.json.decode(content, type=target)
        except msgspec.ValidationError as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc
        except (msgspec.DecodeError, RecursionError) as exc:
            raise ResponseDecodingError(
                f"response body is not valid JSON: {exc}",
            ) from exc

```

`endpoint/src/endpoint/adapters/msgspec.py:61-68`:

```python

        try:
            return msgspec.convert(value, type=target, strict=False)
        except msgspec.ValidationError as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

```

### Context

- **Callers:** `MsgspecAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Related findings:** adapters.pydantic-03, adapters.msgspec-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_failures.py`, `endpoint/tests/test_generics.py`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Severity only. `examples/stripe/client.py` already avoids the union, so no caller meets it.

**First proposal:**

Import `DefinitionError` from `endpoint.errors`, add a helper, and add the same clause to `decode` (before the `DecodeError` clause) and to `convert`.

    def unbuildable(target: Any, exc: Exception) -> DefinitionError:
        """Return the error for a type msgspec cannot build."""
        return DefinitionError(f"MsgspecAdapter cannot build {target!r}: {exc}")

    except (TypeError, NameError) as exc:
        raise unbuildable(target, exc) from exc

**Trade-offs and behavior changes:**

Code that catches `TypeError` or `NameError` here would miss it. A `NameError` raised inside a model's own `__post_init__` would also be reported as `DefinitionError`. A `TypeError` from `__post_init__` is not affected: msgspec already turns it into `ValidationError` (checked on 0.18.4 and 0.23.0). Full `tests` pass on 0.23 and 0.18.4; ruff and mypy pass. No cost on success.

### Test

`decode(b"{}", A | B)` and `convert({}, A | B)` raise `DefinitionError`, for two untagged structs. Fails today, passes with the fix.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- reproduced; it is a declaration mistake that fails loudly on the first call, rated low like adapters.pydantic-03 Severity was medium when first reported.

## adapters.msgspec-03: `convert` lets a `RecursionError` escape

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/msgspec.py:64`. `MsgspecAdapter.convert`, line 64
- Files: `endpoint/src/endpoint/adapters/msgspec.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Elsewhere entry adapters.converter-E1 (this fault); it is correct. `ModelConverter.convert` promises `ResponseValidationError`, and `StdlibAdapter.convert` turns `RecursionError` into it. This one does not. It needs a direct `convert` call or a user's own codec, because `XMLCodec` refuses deep bodies first.

### Evidence

On 3.12 and 3.14:

    class Deep(msgspec.Struct):
        child: "Deep|None" = None
    deep = {}
    for _ in range(100000):
        deep = {"child": deep}
    MsgspecAdapter().convert(deep, Deep)   # RecursionError

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/msgspec.py:63-65`:

```python
            return msgspec.convert(value, type=target, strict=False)
        except msgspec.ValidationError as exc:
            raise ResponseValidationError(
```

### Context

- **Callers:** `MsgspecAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.converter-E1, below.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_failures.py`, `endpoint/tests/test_generics.py`.

**adapters.converter-E1, seen from `adapters.converter`: `MsgspecAdapter.convert` lets a `RecursionError` escape**

`ModelConverter.convert` says a value that does not satisfy the target raises `ResponseValidationError`. `StdlibAdapter.convert` turns `RecursionError` into that. `MsgspecAdapter.convert` catches only `msgspec.ValidationError`, so a very deep value for a recursive struct raises a bare `RecursionError`. It needs a direct `convert` call or a user's own codec: `XMLCodec` refuses deep bodies first, with `ResponseDecodingError` (checked at depth 1000 to 100000). This is not the JSON `decode` path of errors.request-E2 (now adapters.stdlib-02, adapters.dictionary-02, adapters.pydantic-06).

Verdict: confirmed -- covered by adapters.msgspec-03

```python
from __future__ import annotations
import msgspec
from endpoint import *

class Node(msgspec.Struct):
    child: Node | None = None

deep = {}
for _ in range(100000):
    deep = {"child": deep}
MsgspecAdapter().convert(deep, Node)
```

```
3.12: RecursionError maximum recursion depth exceeded while deserializing an object
3.14: RecursionError Stack overflow (used 2912 kB) while deserializing an object
```

### Fix

except (msgspec.ValidationError, RecursionError) as exc:

in `convert`.

**Trade-offs and behavior changes:**

Code that catches `RecursionError` there would miss it. Full `tests`, ruff and mypy pass. No cost on success.

### Test

The script above expects `ResponseValidationError`. Fails today, passes with the fix.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.12 and 3.14; fix and test pass. Covers adapters.converter-E1 (this fault)

## adapters.msgspec-04: A NaN or infinite float is sent as `null`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/msgspec.py:77`. `MsgspecAdapter.encode`, line 77
- Files: `endpoint/src/endpoint/adapters/msgspec.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: Should every adapter refuse NaN and infinity? Recommended: Yes. `encode` already promises valid JSON, and msgspec silently sends `null`. It breaks a server that accepts the bare words, and msgspec bodies that contain a null encode about ten times slower.
- Note: none

### Problem

Elsewhere entry adapters.base-E1 (now adapters.pydantic-05, adapters.stdlib-01, adapters.dictionary-01), msgspec part; it is correct. msgspec writes `null` for NaN and infinity, so a computed value is changed with no error. `ResponseAdapter.encode` promises `RequestEncodingError` for something JSON cannot carry. I rate it low: no example client sends computed floats. The combine step should set one policy for all adapters and apply this only if that policy is "refuse".

### Evidence

On 0.18.4 and 0.23.0, `MsgspecAdapter().encode({'x': float('nan'), 'y': [float('inf')]})` gives `b'{"x":null,"y":[null]}'`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/msgspec.py:76-78`:

```python
        try:
            return bytes(msgspec.json.encode(value))
        except (TypeError, ValueError, RecursionError) as exc:
```

### Context

- **Callers:** `MsgspecAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.base-E1, below.
- **Related findings:** adapters.pydantic-05, adapters.stdlib-01, adapters.dictionary-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_failures.py`, `endpoint/tests/test_generics.py`.

**adapters.base-E1, seen from `adapters.base`: A NaN or infinite float is sent as invalid JSON, or silently as null**

`ResponseAdapter.encode` says it raises `RequestEncodingError` if the value holds something JSON cannot carry. JSON has no NaN or Infinity (RFC 8259, section 6). The stdlib, dictionary and Pydantic adapters write the bare words `NaN` and `Infinity`, so the server gets a body that is not JSON. The msgspec adapter writes `null`, so a computed value is changed with no error. Any caller who sends a computed float meets this. `AdapterRegistry` passes it through.

Verdict: revised -- reproduced for all adapters on 3.12 and 3.14; severity settled

Verifier's note: Low for every adapter (adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01, adapters.base-E1 (now adapters.pydantic-05, adapters.stdlib-01, adapters.dictionary-01)): brief.md gives medium or high only with a real caller, an example client or a named API, and no example sends a float in a JSON body; NaN also needs a caller whose own computation already failed. msgspec writing null is the only silent form and is still low. One policy for all: refuse, as `ResponseAdapter.encode` already documents.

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

### Fix

**The verifier's correction. It wins over the first proposal below:**

Low for every adapter (adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01, adapters.base-E1 (now adapters.pydantic-05, adapters.stdlib-01, adapters.dictionary-01)): brief.md gives medium or high only with a real caller, an example client or a named API, and no example sends a float in a JSON body; NaN also needs a caller whose own computation already failed. msgspec writing null is the only silent form and is still low. One policy for all: refuse, as `ResponseAdapter.encode` already documents. Trade-off to add: `engine.bodies.to_builtins` goes through `encode`, so a form or multipart body holding NaN is refused too (run: today `{"price": NaN}`, after the fix `RequestEncodingError`). Cost measured again on 3.14: 100 structs holding `None` 5.9 to 59 us.

**First proposal:**

Add `import json`, and replace the `return` inside the `try`:

    content = bytes(msgspec.json.encode(value))
    if b"null" in content:
        # msgspec writes a NaN or infinite float as null.
        plain = msgspec.to_builtins(
            value, builtin_types=(msgspec.Raw,), str_keys=True,
        )
        json.dumps(plain, allow_nan=False, default=str)
    return content

**Trade-offs and behavior changes:**

A body with NaN or infinity now raises; a caller who relied on `null` breaks. Outputs were unchanged for structs, tagged structs, dataclasses, `Raw`, `Decimal('NaN')`, int, enum, date and NaN keys, bytes-like values and sets. Cost on encode, once per request body: 100 structs holding `None` went from 5.8 to 50.8 us, one such struct from 0.42 to 3.9 us. A body with no `null` costs about the same (11.6 to 12.3 us, 0.48 to 0.76 us). Full `tests`, ruff and mypy pass.

### Test

`encode({"x": float("nan")})` raises `RequestEncodingError`. Fails today, passes with the fix.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

revised -- reproduced and the fix works on every odd input tried; the trade-off misses the form path

## adapters.msgspec-05: A body with a UTF-8 byte order mark is refused when a type is declared

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/msgspec.py:48`. `MsgspecAdapter.decode`, line 48
- Files: `endpoint/src/endpoint/adapters/msgspec.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`StdlibAdapter` and `DictAdapter` read past a byte order mark. So does this adapter when the target is `None`, because that path uses `parse_json`. With a type it says "response body is not valid JSON". RFC 8259 section 8.1 allows a parser to ignore the mark. Low: no example API is known to send one.

### Evidence

On 0.18.4 and 0.23.0:

    MsgspecAdapter().decode(b'\xef\xbb\xbf[1]', None)   # [1]
    MsgspecAdapter().decode(b'\xef\xbb\xbf[1]', list)   # ResponseDecodingError: JSON is malformed
    StdlibAdapter().decode(b'\xef\xbb\xbf[1]', list)    # [1]

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/msgspec.py:47-49`:

```python
        try:
            return msgspec.json.decode(content, type=target)
        except msgspec.ValidationError as exc:
```

### Context

- **Callers:** `MsgspecAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.parsing-E1, below.
- **Related findings:** adapters.pydantic-08.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_failures.py`, `endpoint/tests/test_generics.py`.

**adapters.parsing-E1, seen from `adapters.parsing`: With a response model, Pydantic and msgspec refuse a body that has a byte order mark**

`parse_json` and `Response.json` read UTF-8 with a byte order mark, and UTF-16. So `StdlibAdapter`, `DictAdapter`, and the Pydantic and msgspec adapters with no model all read it. `PydanticAdapter.decode` and `MsgspecAdapter.decode` with a model raise `ResponseDecodingError` ("not valid JSON"). The same body works or fails by the adapter chosen. No API used by an example is known to send one.

Verdict: confirmed -- reproduced on 3.12 and 3.14; the byte order mark is covered by adapters.msgspec-05 and adapters.pydantic-08. Neither reads UTF-16 with a model, which is rarer still

Same result on 3.12 and 3.14:

```python
from dataclasses import dataclass
from endpoint import StdlibAdapter, PydanticAdapter, MsgspecAdapter
@dataclass
class A:
    a: float
for body in (b'\xef\xbb\xbf{"a":1}', '{"a":1}'.encode("utf-16")):
    for adapter in (StdlibAdapter, PydanticAdapter, MsgspecAdapter):
        try:
            print(adapter.__name__, adapter().decode(body, A))
        except Exception as e:
            print(adapter.__name__, type(e).__name__, str(e)[:110])
```

Output, shortened, the same for both bodies:

```
StdlibAdapter A(a=1)
PydanticAdapter ResponseDecodingError ... Invalid JSON: expected value at line 1 column 1
MsgspecAdapter ResponseDecodingError ... JSON is malformed: invalid character (byte 0)
```

### Fix

Add `from codecs import BOM_UTF8`, and before the `try` in `decode`:

    if content[:3] == BOM_UTF8:
        content = content[3:]

**Trade-offs and behavior changes:**

A body that was refused now decodes. `memoryview` and `str` input, which the signature does not allow but which work today, still give the same result. A body that is only the mark is still a decoding error ("Input data was truncated"). About 0.1 us more on a 2.3 us decode, at the edge of the noise. Full `tests`, ruff and mypy pass. `PydanticAdapter` has the same gap: see adapters.pydantic-08.

### Test

`decode(b"\xef\xbb\xbf[1]", list[int]) == [1]`. Fails today, passes with the fix.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.12 and 3.14; fix and test pass. The pydantic half is adapters.pydantic-08

## adapters.msgspec-06: Nothing checks that JSON decoding is strict

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/adapters/msgspec.py:48`. `MsgspecAdapter.decode`, line 48
- Files: `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The class docstring and `docs/guides/models.md` say JSON is strict. Passing `strict=False` to the JSON decoder keeps the whole suite green. `test_validating_adapters_reject_a_wrong_scalar` sends a number for a string, which lax mode refuses too.

### Evidence

Mutation 7: 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 7 | 48 | JSON decode with `strict=False` | tests | survived | adapters.msgspec-06 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/adapters/msgspec.py:47-49`:

```python
        try:
            return msgspec.json.decode(content, type=target)
        except msgspec.ValidationError as exc:
```

### Context

- **Callers:** `MsgspecAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_failures.py`, `endpoint/tests/test_generics.py`.

### Fix

Add a test:

    def test_json_is_strict():
        class Num(msgspec.Struct):
            page: int = 0
        with pytest.raises(ResponseValidationError):
            MsgspecAdapter().decode(b'{"page": "7"}', Num)

**Trade-offs and behavior changes:**

One test; no source change. It passes on the unchanged module and fails on the mutant.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- mutant 7 passes the full `tests` folder and fails the proposed test

## adapters.msgspec-07: Nothing checks that `encode` maps a `ValueError`

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/adapters/msgspec.py:78`. `MsgspecAdapter.encode`, line 78
- Files: `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

A lone surrogate makes msgspec raise `UnicodeEncodeError`. Dropping `ValueError` from the clause keeps the suite green, and a direct `encode` or `to_builtins` call would then leak it.

### Evidence

Mutation 15: 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 15 | 78 | encode: `ValueError` not mapped | tests | survived | adapters.msgspec-07 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/adapters/msgspec.py:77-79`:

```python
            return bytes(msgspec.json.encode(value))
        except (TypeError, ValueError, RecursionError) as exc:
            raise RequestEncodingError(
```

### Context

- **Callers:** `MsgspecAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_failures.py`, `endpoint/tests/test_generics.py`.

### Fix

Add a test:

    def test_a_lone_surrogate_is_an_encoding_error():
        with pytest.raises(RequestEncodingError):
            MsgspecAdapter().encode("\ud800")

**Trade-offs and behavior changes:**

One test; no source change. It passes on the unchanged module and fails on the mutant.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- mutant 15 passes the full `tests` folder and fails the proposed test

## adapters.msgspec-08: The models guide says a dataclass field holding `None` is omitted

- Severity: low
- Type: contract
- Where: `endpoint/docs/guides/models.md:25-27`, `endpoint/src/endpoint/adapters/msgspec.py:30-32`. `docs/guides/models.md` lines 25-27, against `MsgspecAdapter.encode` and the class docstring, lines 30-32
- Files: `endpoint/docs/guides/models.md`, `endpoint/src/endpoint/adapters/msgspec.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The guide says "a Pydantic or dataclass field holding `None` is omitted". This adapter builds and sends dataclasses too, and writes the field as `null`. A user who moves a client with dataclass bodies to `MsgspecAdapter` sends different requests, and `omit_defaults=True` does not exist for a dataclass. The module's docstring is right; the guide is not.

### Evidence

For `@dataclass class D: a: int | None = None`: `StdlibAdapter().encode(D())` gives `b'{}'`, `PydanticAdapter` the same, `MsgspecAdapter` gives `b'{"a":null}'`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/msgspec.py:29-33`:

```python
    -----
    Requires ``msgspec``, which the framework does not depend on. A
    field holding `None` is sent as ``null``; declare a request struct
    with ``omit_defaults=True`` to leave it out.
    """
```

### Context

- **Callers:** `MsgspecAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_failures.py`, `endpoint/tests/test_generics.py`.

### Fix

In the guide, after that sentence: "`MsgspecAdapter` writes a dataclass as it does a struct, so there the field is sent as `null`."

**Trade-offs and behavior changes:**

Documentation only. Changing the wire form instead would change requests that work today.

### Test

None needed for the text.

### Verified

confirmed -- `b'{"a":null}'` from msgspec, `b'{}'` from the other two, against the guide's sentence

## Considered

- `decode` catches `ValidationError` before `DecodeError`: the first is a subclass of the second, so the order is needed.
- `convert` uses `strict=False` and `decode` does not. XML and CSV carry only text. The docstring says so, and mutation 9 is caught.
- `convert` has no `None` target case. `decode_body` returns before calling it when the model is `None`.
- `import msgspec` inside each method: the library is optional, and `__init__` has already checked it.
- A new decoder per call through `msgspec.json.decode`: no measured need for a cached one.
- A UTF-16 or UTF-32 body is refused here and read by `StdlibAdapter`. RFC 8259 requires UTF-8.
- A top-level `bytearray` or `memoryview` body is sent as a base64 string, while the other adapters refuse it. That is msgspec's documented form for binary values, and the same form is used for struct fields.
- A `KeyError` raised by a model's `__post_init__` escapes. It is the model author's code; msgspec already maps `ValueError` and `TypeError`.
- Very large integers encode and decode correctly on 0.18.4 and 0.23.0.
- adapters.base-E2 (now adapters.pydantic-06, adapters.stdlib-02, adapters.dictionary-02) says this adapter already maps a deep request body to `RequestEncodingError`. Correct, and mutation 13 is caught.

Every mutation tried is in `../original/modules/adapters.msgspec.md`.

## Minor

- none

## Unproven

- none
