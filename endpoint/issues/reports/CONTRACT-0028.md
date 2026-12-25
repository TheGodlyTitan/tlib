---
id: CONTRACT-0028
title: "`lists=\"entry\"` is accepted and does nothing"
type: contract
severity: low
status: fixed
where: "src/endpoint/codecs/xml_codec.py:41-42"
symbol: "XMLCodec.__init__"
files:
  - "src/endpoint/codecs/xml_codec.py"
  - "tests/test_formats.py"
depends: []
after: []
known_as:
  - "HUNT-001/codecs.xml_codec-04"
question: ""
answer: ""
note: ""
commits:
  - "8d01da64464d6095d102c387e7de02bec79d6df9"
duplicate_of: ""
---

## Problem

A string is an `Iterable[str]`, so it type-checks and becomes a set of letters. `("entry")` without the comma is an easy slip. No error appears. A single entry then comes back as a mapping, not a list, and the caller's loop walks its keys.

## Evidence

```python
c = XMLCodec(lists=("entry"))
c.lists                                  # frozenset({'e', 'n', 't', 'r', 'y'})
c.decode(b"<r><entry>1</entry></r>")     # {'entry': '1'}
```

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/xml_codec.py:40-43`:

```python

    def __init__(self, lists: Iterable[str] = ()) -> None:
        self.lists = frozenset(lists)

```

## Context

- **Callers:** `XMLCodec` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_codecs.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_declarations.py`.

Legacy HUNT-001/codecs.xml_codec-04 · local/endpoint/hunts/001/findings.md:221 · local/endpoint/hunts/001/modules/codecs.xml_codec.md:261

`endpoint/src/endpoint/codecs/xml_codec.py:41-42`. `XMLCodec.__init__`, lines 41-42

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/codecs.xml_codec.md:128, trace.md:128. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 8d01da6.

## Fix

```python
from endpoint.errors import ConfigurationError

        if isinstance(lists, str):
            raise ConfigurationError(
                f"lists takes several names; write ({lists!r},)",
            )
```
Tested alone: `tests` 1603 passed, 1 skipped (3.12: 1601, 3 skipped); example tests 433 passed; ruff and mypy pass.

**Trade-offs and behavior changes:**

`XMLCodec(lists="a")` works today by accident for a one-letter name, and would now raise. Longer strings never worked, unless a child was one letter of the string. The signature does not change.

## Test

```python
def test_one_name_as_a_string_is_refused():
    with pytest.raises(ConfigurationError, match="entry"):
        XMLCodec(lists="entry")
```

The hunt named no test file. `endpoint/tests/test_formats.py` is where tests of this code are now.

## Verified

confirmed -- reproduced; the fix alone passes
