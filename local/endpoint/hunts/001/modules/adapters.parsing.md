# Module: adapters.parsing

- Stage: verified
- File: endpoint/src/endpoint/adapters/parsing.py

## adapters.parsing-01: A long `Decimal` sent as a JSON number is rounded, and no page says so

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/adapters/parsing.py:25`. `parse_json`, line 25; `docs/guides/models.md`, "Choosing an adapter"
- Files: `endpoint/src/endpoint/adapters/parsing.py`, `endpoint/docs/guides/models.md`, `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: Document that a long `Decimal` is rounded, or read exact decimals? Recommended: Document it.
- Note: none

### Problem

From adapters.structure-E2 (this fault). `json.loads` reads a number with a fraction as a `float`. A field declared `Decimal` then gets a rounded value with no error. `StdlibAdapter` (the default) and `PydanticAdapter` do this. `MsgspecAdapter` keeps every digit. Numbers of up to 15 digits keep their value, but `1.10` becomes `Decimal('1.1')`. Numbers sent as text are exact. No example client declares a `Decimal`.

### Evidence

Python 3.14 with `PYTHONPATH=snapshot/src`:

```python
from dataclasses import dataclass
from decimal import Decimal
from endpoint import StdlibAdapter, PydanticAdapter, MsgspecAdapter
@dataclass
class P:
    price: Decimal
for a in (StdlibAdapter, PydanticAdapter, MsgspecAdapter):
    print(a.__name__, a().decode(b'{"price": 12345678901234567.89}', P))
```

```
StdlibAdapter P(price=Decimal('12345678901234568'))
PydanticAdapter P(price=Decimal('12345678901234568'))
MsgspecAdapter P(price=Decimal('12345678901234567.89'))
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/parsing.py:24-26`:

```python
    try:
        return json.loads(content)
    except (ValueError, RecursionError) as exc:
```

### Context

- **Callers:** `parse_json` is used at `endpoint/src/endpoint/adapters/dictionary.py:27`, `endpoint/src/endpoint/adapters/msgspec.py:43`, `endpoint/src/endpoint/adapters/pydantic.py:63`, `endpoint/src/endpoint/adapters/stdlib.py:41`. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.structure-E2, below.

**adapters.structure-E2, seen from `adapters.structure`: A `Decimal` read from a JSON number loses digits**

`parse_json` calls `json.loads`, which turns a number with a fraction into a float. `build_scalar` receives the rounded float, so a field declared `Decimal` gets a wrong amount with no error. Numbers sent as text are not affected. `PydanticAdapter` rounds this number too; `MsgspecAdapter` does not.

Verdict: revised -- reproduced, but it needs more than about 17 significant digits

Verifier's note: Severity low. `19.99` and other ordinary amounts are exact, because `Decimal` is made from the float's shortest text. Only longer numbers sent as JSON numbers are rounded, as with `PydanticAdapter`. A line in `docs/guides/models.md` is enough unless the owner wants exact decimals.

Same output on Python 3.12 and 3.14:

```python
from decimal import Decimal
from endpoint import StdlibAdapter, PydanticAdapter, MsgspecAdapter
for adapter in (StdlibAdapter, PydanticAdapter, MsgspecAdapter):
    print(adapter.__name__, repr(adapter().decode(b"12345678901234567.89", Decimal)))
```
```
StdlibAdapter Decimal('12345678901234568')
PydanticAdapter Decimal('12345678901234568')
MsgspecAdapter Decimal('12345678901234567.89')
```

No fix was tried. `parse_float=Decimal` alone would also put `Decimal` values in fields declared `float`. A line in `docs/guides/models.md` may be enough.

### Fix

Say it in the guide, after "other adapters convert them to the declared scalar." Do not change the parser. `parse_float=Decimal` would put `Decimal` values in `float` fields and in the dictionaries `DictAdapter` returns.

```markdown
A JSON number with a fraction is read as a `float` first, so `StdlibAdapter`
and `PydanticAdapter` may round a `Decimal` of more than 15 digits, with no
error. To keep every digit, have it sent as text or use `MsgspecAdapter`.
```

**Trade-offs and behavior changes:**

No code or public API change. With only this edit, the full `tests` folder (1603 passed, 1 skipped), ruff and mypy pass. The rounding stays. If the owner wants exact decimals from the default adapter, that is a design change that was not tried here.

### Test

None for a docs line. `tests/test_docs.py` still passes.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.12 and 3.14 (`19.99` is exact, long numbers are rounded); the guide line passes the full tests. Covers adapters.structure-E2 (this fault)

## adapters.parsing-02: No test checks which encodings are read, which are refused, or that numbers stay floats

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/adapters/parsing.py:24-26`. `parse_json`, lines 24 to 26
- Files: `endpoint/tests/test_adapters.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Three changes to the parser pass the whole suite. Catching only `JSONDecodeError` lets a raw `UnicodeDecodeError` escape for a Latin-1 body. Decoding as strict UTF-8 stops a body with a byte order mark, or in UTF-16, being read. `parse_float=Decimal` changes the type of every number with a fraction.

### Evidence

Mutations 3, 6 and 7 below survive the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 3 | 26 | Catch `json.JSONDecodeError` in place of `ValueError` | all of `tests` | survived | adapters.parsing-02 |
| 6 | 25 | `json.loads(content.decode('utf-8'))` | all of `tests` | survived | adapters.parsing-02 |
| 7 | 25 | Add `parse_float=Decimal` | all of `tests` | survived | adapters.parsing-02 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/adapters/parsing.py:23-27`:

```python
    """
    try:
        return json.loads(content)
    except (ValueError, RecursionError) as exc:
        raise ResponseDecodingError(
```

### Context

- **Callers:** `parse_json` is used at `endpoint/src/endpoint/adapters/dictionary.py:27`, `endpoint/src/endpoint/adapters/msgspec.py:43`, `endpoint/src/endpoint/adapters/pydantic.py:63`, `endpoint/src/endpoint/adapters/stdlib.py:41`. Found by searching for the name.

### Fix

Add to `tests/test_adapters.py` (merge the imports with those already there):

```python
import pytest

from endpoint import ResponseDecodingError, DictAdapter


@pytest.mark.parametrize("body", [b"\xef\xbb\xbf[1.5]", "[1.5]".encode("utf-16")])
def test_json_in_a_unicode_encoding_is_read(body):
    value = DictAdapter().decode(body, None)
    assert value == [1.5] and type(value[0]) is float


def test_json_in_another_charset_is_a_decoding_error():
    with pytest.raises(ResponseDecodingError):
        DictAdapter().decode(b'"\xe9"', None)
```

**Trade-offs and behavior changes:**

Tests only. They fix today's lenient reading of BOM and UTF-16 as intended. Run as a separate file on the unchanged module: 3 passed. Each of the three mutants fails at least one of them.

### Test

These are the tests.

### Verified

confirmed -- mutants 3, 6 and 7 pass the full `tests` folder and each fails the proposed tests, which pass unchanged on 3.12 and 3.14

## Considered

- **`NaN` and `Infinity` are accepted**, although the docstring says "If it is not JSON". This is what `json.loads` does, and `Response.json` and `PydanticAdapter` accept them too. Refusing them would turn responses that work today into errors. `MsgspecAdapter` with a model refuses them.
- **`Response.json` in `messages/response.py` repeats the same `try`.** It cannot import from `adapters`, which is a higher layer (`tests/test_layers.py`). It also returns `None` for an empty body, and `parse_json` does not. Sharing about five lines would need a new module in `messages`. The two behave the same today on every body tried except the empty one.
- **The declared charset is ignored.** JSON between systems must be UTF-8 (RFC 8259, section 8.1). A Latin-1 body raises `ResponseDecodingError`, not a wrong value.
- **A lone surrogate is let through** (`"\ud800"` as raw bytes). `json.loads` does the same for the escaped form, which is valid JSON text.
- **An integer of more than 4300 digits** raises `ResponseDecodingError` through `ValueError`. This is Python's own limit, and the message names it.

Every mutation tried is in `../original/modules/adapters.parsing.md`.

## Minor

- none

## Unproven

- none
