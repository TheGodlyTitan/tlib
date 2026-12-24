# Module: adapters.stdlib

- Stage: verified
- File: endpoint/src/endpoint/adapters/stdlib.py

## adapters.stdlib-01: A NaN or infinite float is sent as invalid JSON

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/stdlib.py:61`. `StdlibAdapter.encode`, line 61
- Files: `endpoint/src/endpoint/adapters/stdlib.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: Should every adapter refuse NaN and infinity? Recommended: Yes. `encode` already promises valid JSON, and msgspec silently sends `null`. It breaks a server that accepts the bare words, and msgspec bodies that contain a null encode about ten times slower.
- Note: none

### Problem

Elsewhere entry adapters.base-E1 (now adapters.pydantic-05, adapters.msgspec-04, adapters.dictionary-01), stdlib part; it is correct. JSON has no NaN or Infinity. `encode` writes the bare words `NaN` and `Infinity`, so the server gets a body that is not JSON. `ResponseAdapter.encode` promises `RequestEncodingError` for a value JSON cannot carry. This is the default adapter. It is rated low because no example client on it sends computed floats. The combine step should set one policy for all adapters (adapters.dictionary-01, adapters.msgspec-04, adapters.stdlib-E1 (now adapters.pydantic-05, adapters.pydantic-06)).

### Evidence

[RFC 8259 section 6](https://www.rfc-editor.org/rfc/rfc8259#section-6) does not permit them. [Python's `json` docs](https://docs.python.org/3.12/library/json.html#infinite-and-nan-number-values) say the default output is outside the specification. Script, same output on 3.12 and 3.14:

    from endpoint import Client, StdlibAdapter
    from endpoint.testing import MockTransport, Route

    class Api(Client):
        HOST = "https://api.example.com"

    print(StdlibAdapter().encode({"a": [float("-inf")]}))
    t = MockTransport([Route.json("POST", "/x", {})])
    Api(transport=t).request("POST", "/x", dict, body={"price": float("nan")})
    print(t.last.content)

Output:

    b'{"a": [-Infinity]}'
    b'{"price": NaN}'

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 20 | 61 | `allow_nan=False` | full | survived | adapters.stdlib-01 |

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/stdlib.py:60-62`:

```python
        try:
            return json.dumps(value, default=plain_value).encode("utf-8")
        except (TypeError, ValueError) as exc:
```

### Context

- **Callers:** `StdlibAdapter` is used at `endpoint/src/endpoint/clients/base.py:204`. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.base-E1, below.
- **Related findings:** adapters.dictionary-01, adapters.msgspec-04.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_adapters.py`, `endpoint/tests/test_formats.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_references.py`.

**adapters.base-E1, seen from `adapters.base`: A NaN or infinite float is sent as invalid JSON, or silently as null**

`ResponseAdapter.encode` says it raises `RequestEncodingError` if the value holds something JSON cannot carry. JSON has no NaN or Infinity (RFC 8259, section 6). The stdlib, dictionary and Pydantic adapters write the bare words `NaN` and `Infinity`, so the server gets a body that is not JSON. The msgspec adapter writes `null`, so a computed value is changed with no error. Any caller who sends a computed float meets this. `AdapterRegistry` passes it through.

Verdict: revised -- reproduced for all adapters on 3.12 and 3.14; severity settled

Verifier's note: Low for every adapter (adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01, adapters.base-E1 (now adapters.pydantic-05, adapters.msgspec-04, adapters.dictionary-01)): brief.md gives medium or high only with a real caller, an example client or a named API, and no example sends a float in a JSON body; NaN also needs a caller whose own computation already failed. msgspec writing null is the only silent form and is still low. One policy for all: refuse, as `ResponseAdapter.encode` already documents.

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

The existing `except ValueError` already raises `RequestEncodingError`.

    return json.dumps(
        value, default=plain_value, allow_nan=False,
    ).encode("utf-8")

**Trade-offs and behavior changes:**

NaN and infinite floats are now refused, as values, dataclass fields and dictionary keys. A server that accepted the bare words stops getting them. Other formats that pass through `engine.bodies.to_builtins` change too, and some of those can carry `nan`: a form body `{"price": nan}` was sent as `price=nan`, and a CSV body `[{"price": nan}]` as `price\r\nnan`; both are now refused. So is a single float multipart body. A multipart mapping is unchanged. A query model sent with `spread` goes through the same function (read, not run). `Decimal("NaN")` is still sent as `"NaN"`. `None`, strings, big ints, surrogates, tuple keys and circular values gave the same output as before. No signature changes. Speed is unchanged, because `default=` already builds a new encoder on each call: 2.43 to 2.38 us on 3.12 and 2.75 to 2.77 us on 3.14 for a small body, and no change beyond noise for 1000 rows. Alone, this passes full `tests` on 3.12 and 3.14, ruff on the module and mypy on `src`.

### Test

Fails today, passes with the fix.

    def test_the_standard_library_adapter_refuses_a_number_json_has_no_word_for():
        with pytest.raises(RequestEncodingError):
            StdlibAdapter().encode({"x": float("nan")})

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.12 and 3.14; fix and test pass on both; low matches adapters.base-E1 (now adapters.pydantic-05, adapters.msgspec-04, adapters.dictionary-01)

## adapters.stdlib-02: A very deeply nested request body raises a bare `RecursionError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/stdlib.py:62`. `StdlibAdapter.encode`, line 62
- Files: `endpoint/src/endpoint/adapters/stdlib.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Elsewhere entries adapters.base-E2 (now adapters.pydantic-06, adapters.dictionary-02) and errors.request-E2 (now adapters.dictionary-02, adapters.pydantic-06), stdlib part; both describe this one `except` and are correct. The error is not an `EndpointError`, so `except EndpointError` misses it. `convert` in this class and `MsgspecAdapter.encode` already handle it.

### Evidence

Run on 3.12 and 3.14:

    from endpoint import StdlibAdapter
    deep = []
    for _ in range(100_000):
        deep = [deep]
    StdlibAdapter().encode(deep)

Output: `RecursionError` (3.12: "maximum recursion depth exceeded while encoding a JSON object"; 3.14: "Stack overflow ... while encoding a JSON object"). `Client.request("POST", "/x", dict, body=deep)` ends the same way.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/stdlib.py:61-63`:

```python
            return json.dumps(value, default=plain_value).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise RequestEncodingError(
```

### Context

- **Callers:** `StdlibAdapter` is used at `endpoint/src/endpoint/clients/base.py:204`. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.base-E2, errors.request-E2, below.
- **Related findings:** adapters.libraries-02.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_adapters.py`, `endpoint/tests/test_formats.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_references.py`.

**adapters.base-E2, seen from `adapters.base`: A very deeply nested request body raises a bare `RecursionError`**

`encode` in these three adapters catches `TypeError` and `ValueError` only. A deeply nested value raises `RecursionError`, not `RequestEncodingError`. `MsgspecAdapter.encode` already catches it. This is the request side; errors.request-E2 (now adapters.dictionary-02, adapters.pydantic-06) is the response side.

Verdict: confirmed -- reproduced on 3.12 and 3.14 for stdlib, dictionary and Pydantic; msgspec already maps it

run on 3.12 and 3.14:
```python
from endpoint import StdlibAdapter
deep = []
for _ in range(100000): deep = [deep]
StdlibAdapter().encode(deep)   # RecursionError
```
`Client.request(..., body=deep)` also ends in `RecursionError` (3.14). `DictAdapter`, `PydanticAdapter` and `AdapterRegistry` do the same; `MsgspecAdapter` raises `RequestEncodingError`.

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

Code that caught `RecursionError` from this call now gets `RequestEncodingError`, with the original as `__cause__`. The other probe outputs did not change, and successful calls run the same code. `AdapterRegistry` still raises a bare `RecursionError`, from its own walk before this method (adapters.libraries-02). Alone, this passes full `tests` on 3.12 and 3.14, ruff on the module and mypy on `src`.

### Test

Fails today, passes with the fix.

    def test_the_standard_library_adapter_refuses_a_body_nested_too_deeply():
        deep: list = []
        for _ in range(100_000):
            deep = [deep]
        with pytest.raises(RequestEncodingError):
            StdlibAdapter().encode(deep)

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.12 and 3.14; fix and test pass on both. Same cause as adapters.base-E2 (now adapters.pydantic-06, adapters.dictionary-02); this finding owns the `stdlib.py` line only

## adapters.stdlib-03: No test checks that a text body is quoted, or that a validation error keeps its cause

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/adapters/stdlib.py:58-61`, `endpoint/src/endpoint/adapters/stdlib.py:48-50`. `StdlibAdapter.encode`, lines 58-61; `StdlibAdapter.convert`, lines 48-50
- Files: `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`encode` could send a `str` body as raw text instead of a JSON string, and every test would pass. `convert` could drop the cause, although `ResponseValidationError` says it "stays available as `__cause__`". It could also drop the target type from the message.

### Evidence

Mutations 6, 8 and 12 below survived the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 6 | 49 | Message drops the target type | full | survived | adapters.stdlib-03. A first run failed only on the timing test noted under Unproven |
| 8 | 50 | `Mismatch` raised `from None` | full | survived | adapters.stdlib-03 |
| 12 | 58 | A `str` is also sent raw | full | survived | adapters.stdlib-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/adapters/stdlib.py:47-51`:

```python
        except Mismatch as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc
        except RecursionError as exc:
```

`endpoint/src/endpoint/adapters/stdlib.py:57-62`:

```python
        """Return `value` serialised as JSON, by alias where one is set."""
        if isinstance(value, bytes):
            return value
        try:
            return json.dumps(value, default=plain_value).encode("utf-8")
        except (TypeError, ValueError) as exc:
```

### Context

- **Callers:** `StdlibAdapter` is used at `endpoint/src/endpoint/clients/base.py:204`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_adapters.py`, `endpoint/tests/test_formats.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_references.py`.

### Fix

Add the two tests below. No source change.

**Trade-offs and behavior changes:**

The first test fixes the quoted form, and the second that the message holds the type's `repr`. Both pass on the current code and ruff passes on them.

### Test

Each mutation makes one of them fail.

    def test_a_text_body_is_sent_as_a_json_string():
        assert StdlibAdapter().encode("a") == b'"a"'

    def test_a_validation_error_names_the_target_and_keeps_its_cause():
        with pytest.raises(ResponseValidationError, match=r"list\[int\]") as caught:
            StdlibAdapter().convert("x", list[int])
        assert caught.value.__cause__ is not None

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- mutants 6, 8 and 12 pass the full `tests` folder and each fails one of the two tests

## Considered

- **A `TypedDict` keeps unknown keys**, although the class docstring says "Unknown keys are dropped". That sentence is in the paragraph about dataclass fields, and a `TypedDict` result is the server's own dictionary.
- **A missing `TypedDict` key is not refused.** The docstring and the table in `adapters/__init__.py` promise this for dataclasses only.
- **Every `RecursionError` in `convert` is reported as deep nesting**, even one from a model's `__post_init__`. That case is very unlikely and the cause is kept.
- **`DefinitionError` passes through `convert`.** It is a fault in the declaration, not in the response.
- **Empty content returns `None`** without looking at the target. All shipped adapters do this, and `engine.responses.decode_body` handles empty bodies first.
- **`bytes` are sent unchanged**, although `encode` says it returns JSON. The caller has already encoded them, and a test pins it for every adapter.

Every mutation tried is in `../original/modules/adapters.stdlib.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* `tests/test_transports.py::test_a_slow_answer_times_out_and_is_repeated[awaited]` failed once during a mutation run, on a change that cannot affect it, and passed on the rerun. It looks timing-dependent. Running it many times under load would settle it.
