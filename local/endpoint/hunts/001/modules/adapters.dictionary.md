# Module: adapters.dictionary

- Stage: verified
- File: endpoint/src/endpoint/adapters/dictionary.py

## adapters.dictionary-01: A NaN or infinite float is sent as invalid JSON

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/dictionary.py:38`. `DictAdapter.encode`, line 38
- Files: `endpoint/src/endpoint/adapters/dictionary.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: Should every adapter refuse NaN and infinity? Recommended: Yes. `encode` already promises valid JSON, and msgspec silently sends `null`. It breaks a server that accepts the bare words, and msgspec bodies that contain a null encode about ten times slower.
- Note: none

### Problem

Confirms the `adapters.dictionary` part of adapters.base-E1 (now adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01). JSON has no NaN or Infinity. `encode` writes the bare words `NaN` and `Infinity`, so the server gets a body that is not JSON. `ResponseAdapter.encode` promises `RequestEncodingError` for a value JSON cannot carry. Anyone who sends a computed float through `DictAdapter` meets this.

### Evidence

[RFC 8259 section 6](https://www.rfc-editor.org/rfc/rfc8259#section-6) does not permit Infinity or NaN. [Python's `json` docs](https://docs.python.org/3.12/library/json.html#infinite-and-nan-number-values) say the default output is outside the specification. Script:

    from endpoint import Client, DictAdapter
    from endpoint.testing import MockTransport, Route

    class Api(Client):
        HOST = "https://api.example.com"

    t = MockTransport([Route.json("POST", "/x", {})])
    Api(transport=t, adapter=DictAdapter()).request("POST", "/x", dict, body={"price": float("nan")})
    print(t.last.content)

Output on 3.12 and 3.14: `b'{"price": NaN}'`. `DictAdapter().encode([float("-inf")])` gives `b'[-Infinity]'`.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 18 | 38 | `allow_nan=False` | full | survived | adapters.dictionary-01 |

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/dictionary.py:37-39`:

```python
        try:
            return json.dumps(value).encode("utf-8")
        except (TypeError, ValueError) as exc:
```

### Context

- **Callers:** `DictAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.base-E1, below.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_adapters.py`, `endpoint/tests/test_formats.py`.

**adapters.base-E1, seen from `adapters.base`: A NaN or infinite float is sent as invalid JSON, or silently as null**

`ResponseAdapter.encode` says it raises `RequestEncodingError` if the value holds something JSON cannot carry. JSON has no NaN or Infinity (RFC 8259, section 6). The stdlib, dictionary and Pydantic adapters write the bare words `NaN` and `Infinity`, so the server gets a body that is not JSON. The msgspec adapter writes `null`, so a computed value is changed with no error. Any caller who sends a computed float meets this. `AdapterRegistry` passes it through.

Verdict: revised -- reproduced for all adapters on 3.12 and 3.14; severity settled

Verifier's note: Low for every adapter (adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01, adapters.base-E1 (now adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01)): brief.md gives medium or high only with a real caller, an example client or a named API, and no example sends a float in a JSON body; NaN also needs a caller whose own computation already failed. msgspec writing null is the only silent form and is still low. One policy for all: refuse, as `ResponseAdapter.encode` already documents.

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

Severity only.

**First proposal:**

return json.dumps(value, allow_nan=False).encode("utf-8")

The existing `except ValueError` turns the refusal into `RequestEncodingError`. The same change in the other adapters belongs to the owner of adapters.base-E1 (now adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01).

**Trade-offs and behavior changes:**

A NaN or infinite float (value or dictionary key) is now refused. A server that accepted the bare words stops getting them. It also affects bodies that pass through `engine.bodies.to_builtins` with this adapter: a form body `{"price": nan}` was sent as `price=nan` and is now refused, and so is a single float multipart body (`body=float("inf")`). A multipart mapping such as `{"price": nan}` is unchanged. A CSV body given as one dictionary already failed and now fails with this message. Other odd inputs in the probe gave the same output. A non-default argument makes `json.dumps` build a new encoder each call: a small body went from 2.25 to 2.85 us (3.12) and 2.47 to 3.15 us (3.14), and a 1000-row body did not change beyond noise. No public signature changes. Until the other adapters change, they still send `NaN`. Alone, this passes the full tests on 3.12 and 3.14, ruff and mypy.

### Test

In `tests/test_adapters.py` (fails before the fix, passes after):

    @pytest.mark.parametrize("number", [float("nan"), float("inf")])
    def test_a_dict_adapter_refuses_a_number_json_lacks(number):
        with pytest.raises(RequestEncodingError):
            DictAdapter().encode({"a": number})

### Verified

revised -- reproduced on 3.12 and 3.14 and the fix passes on both; low, as settled under adapters.base-E1 (now adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01): no example or named API sends a float through `DictAdapter` Severity was medium when first reported.

## adapters.dictionary-02: A very deeply nested request body raises a bare `RecursionError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/adapters/dictionary.py:39`. `DictAdapter.encode`, line 39
- Files: `endpoint/src/endpoint/adapters/dictionary.py`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Confirms the `adapters.dictionary` part of adapters.base-E2 (now adapters.pydantic-06, adapters.stdlib-02) and errors.request-E2 (now adapters.stdlib-02, adapters.pydantic-06) (both describe this one `except`). The error is not an `EndpointError`, so `except EndpointError` misses it. `MsgspecAdapter.encode` already catches it.

### Evidence

Run on 3.12 and 3.14:

    from endpoint import DictAdapter
    deep = []
    for _ in range(100000): deep = [deep]
    DictAdapter().encode(deep)

Output: `RecursionError` (3.12: "maximum recursion depth exceeded while encoding a JSON object"; 3.14: "Stack overflow ... while encoding a JSON object"). `Client.request(..., body=deep, adapter=DictAdapter())` ends the same way.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/dictionary.py:38-40`:

```python
            return json.dumps(value).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise RequestEncodingError(
```

### Context

- **Callers:** `DictAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.base-E2, errors.request-E2, below.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_adapters.py`, `endpoint/tests/test_formats.py`.

**adapters.base-E2, seen from `adapters.base`: A very deeply nested request body raises a bare `RecursionError`**

`encode` in these three adapters catches `TypeError` and `ValueError` only. A deeply nested value raises `RecursionError`, not `RequestEncodingError`. `MsgspecAdapter.encode` already catches it. This is the request side; errors.request-E2 (now adapters.stdlib-02, adapters.pydantic-06) is the response side.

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

Code that caught `RecursionError` from this call now gets `RequestEncodingError`, with the original as `__cause__`. The other probe outputs did not change, and successful calls run the same code. Alone, this passes the full tests on 3.12 and 3.14, ruff and mypy.

### Test

In `tests/test_adapters.py` (fails before the fix, passes after on 3.14):

    def test_a_dict_adapter_refuses_a_body_nested_too_deeply():
        deep: list[Any] = []
        for _ in range(100_000):
            deep = [deep]
        with pytest.raises(RequestEncodingError):
            DictAdapter().encode(deep)

### Verified

confirmed -- reproduced on 3.12 and 3.14; fix and test pass on both. Same cause as adapters.base-E2 (now adapters.pydantic-06, adapters.stdlib-02); this finding owns the `dictionary.py` line only (stdlib-02 and pydantic-06 own theirs)

## adapters.dictionary-03: No test checks the bytes `DictAdapter.encode` writes

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/adapters/dictionary.py:38`. `DictAdapter.encode`, line 38; `tests/test_adapters.py` `test_plain_values_become_json`
- Files: `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The only test of the output decodes it with `json.loads`, which also reads UTF-16. A string body is never tried. So the adapter could send UTF-16, or send a `str` body as raw text instead of a JSON string, and every test would pass.

### Evidence

Mutations 12, 13 and 14 below survived the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 12 | 37 | A `str` is returned as raw UTF-8 | full | survived | adapters.dictionary-03 |
| 13 | 38 | Encode as UTF-16 | full | survived | adapters.dictionary-03 |
| 14 | 38 | `ensure_ascii=False` | full | survived | adapters.dictionary-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/adapters/dictionary.py:37-39`:

```python
        try:
            return json.dumps(value).encode("utf-8")
        except (TypeError, ValueError) as exc:
```

### Context

- **Callers:** `DictAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_adapters.py`, `endpoint/tests/test_formats.py`.

### Fix

Add the test below. No source change.

**Trade-offs and behavior changes:**

The test fixes the ASCII-escaped form, so a deliberate move to raw UTF-8 output would need it updated. It passes on the current code, ruff passes on the test file.

### Test

It fails under each of mutations 12, 13 and 14:

    def test_a_dict_adapter_writes_ascii_json():
        assert DictAdapter().encode("é") == b'"\\u00e9"'

### Verified

confirmed -- mutants 12, 13 and 14 pass the full `tests` folder and each fails the proposed test, which passes unchanged on 3.12 and 3.14

## Considered

- `encode` has no `default=` hook, so a `date`, `Enum`, `set`, `Decimal` or dataclass body is refused, while `StdlibAdapter` writes them. The adapter is for SDKs that work in dictionaries, and the refusal is a clear `RequestEncodingError`, not wrong data. No example uses `DictAdapter`.
- `decode` and `convert` ignore `target`. That is the documented purpose (class docstring, `docs/guides/models.md`, `docs/reference.md`).
- `convert` returns text from XML and CSV bodies unchanged. That is "ignores the declared model" again.
- The `bytes` pass-through repeats one in `engine.bodies.encode_body`. It is kept: `ResponseAdapter.encode` is public, every adapter does it, and `test_bytes_are_sent_as_they_are` checks it.
- "Depends on nothing outside the standard library" while importing `endpoint.errors` and `.parsing`: it means no third-party library.

Every mutation tried is in `../original/modules/adapters.dictionary.md`.

## Minor

- none

## Unproven

- none
