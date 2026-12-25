---
id: CONTRACT-0012
title: "A long `Decimal` sent as a JSON number is rounded, and no page says so"
type: contract
severity: low
status: fixed
where: "src/endpoint/adapters/parsing.py:25"
symbol: "parse_json"
files:
  - "src/endpoint/adapters/parsing.py"
  - "docs/guides/models.md"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "HUNT-001/adapters.parsing-01"
question: "Document that a long `Decimal` is rounded, or read exact decimals? Recommended: Document it."
answer: "recommended"
note: ""
commits:
  - "5d052a8459d2fcecdc1ab6013dc6be6e74871fb4"
duplicate_of: ""
---

## Problem

From adapters.structure-E2 (this fault). `json.loads` reads a number with a fraction as a `float`. A field declared `Decimal` then gets a rounded value with no error. `StdlibAdapter` (the default) and `PydanticAdapter` do this. `MsgspecAdapter` keeps every digit. Numbers of up to 15 digits keep their value, but `1.10` becomes `Decimal('1.1')`. Numbers sent as text are exact. No example client declares a `Decimal`.

## Evidence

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

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/parsing.py:24-26`:

```python
    try:
        return json.loads(content)
    except (ValueError, RecursionError) as exc:
```

## Context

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

Legacy HUNT-001/adapters.parsing-01 · local/endpoint/hunts/001/findings.md:146 · local/endpoint/hunts/001/modules/adapters.parsing.md:6

`endpoint/src/endpoint/adapters/parsing.py:25`. `parse_json`, line 25; `docs/guides/models.md`, "Choosing an adapter"

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/adapters.parsing.md:5, trace.md:43. Raised low, verdict confirmed, first check passed, changes docs, side effect -. Converted scope is historical. Legacy commits 5d052a8.

## Fix

Say it in the guide, after "other adapters convert them to the declared scalar." Do not change the parser. `parse_float=Decimal` would put `Decimal` values in `float` fields and in the dictionaries `DictAdapter` returns.

```markdown
A JSON number with a fraction is read as a `float` first, so `StdlibAdapter`
and `PydanticAdapter` may round a `Decimal` of more than 15 digits, with no
error. To keep every digit, have it sent as text or use `MsgspecAdapter`.
```

**Trade-offs and behavior changes:**

No code or public API change. With only this edit, the full `tests` folder (1603 passed, 1 skipped), ruff and mypy pass. The rounding stays. If the owner wants exact decimals from the default adapter, that is a design change that was not tried here.

## Test

None for a docs line. `tests/test_docs.py` still passes.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

## Verified

confirmed -- reproduced on 3.12 and 3.14 (`19.99` is exact, long numbers are rounded); the guide line passes the full tests. Covers adapters.structure-E2 (this fault)
