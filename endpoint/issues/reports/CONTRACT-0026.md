---
id: CONTRACT-0026
title: "`encode` refuses a mapping and says it must be a mapping"
type: contract
severity: low
status: fixed
where: "src/endpoint/codecs/form_codec.py:42"
symbol: "FormCodec.encode"
files:
  - "src/endpoint/codecs/form_codec.py"
  - "tests/test_formats.py"
depends: []
after: []
known_as:
  - "HUNT-001/codecs.form_codec-04"
question: ""
answer: ""
note: ""
commits:
  - "4dc6fc8ca01b7b17cc83174dca6499d83f3ed560"
duplicate_of: ""
---

## Problem

The check is `isinstance(value, dict)`. A `MappingProxyType`, `UserDict` or `ChainMap` is refused with "a form body must be a mapping, got mappingproxy". The same mapping one level down is accepted, because `flatten_pairs` tests `Mapping`. Only direct use of the codec meets this.

## Evidence

On 3.14:

    FormCodec().encode(MappingProxyType({"a": 1}))
    # RequestEncodingError: a form body must be a mapping, got mappingproxy
    FormCodec().encode({"m": MappingProxyType({"a": 1})})
    # b'm%5Ba%5D=1'

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/form_codec.py:41-43`:

```python
        """Return one mapping as form pairs, nesting written in brackets."""
        if not isinstance(value, dict):
            raise RequestEncodingError(
```

## Context

- **Callers:** `FormCodec` is used at `endpoint/src/endpoint/codecs/registry.py:28`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_codecs.py`, `endpoint/tests/test_encoding.py`, `endpoint/tests/test_formats.py`.

Legacy HUNT-001/codecs.form_codec-04 · local/endpoint/hunts/001/findings.md:213 · local/endpoint/hunts/001/modules/codecs.form_codec.md:274

`endpoint/src/endpoint/codecs/form_codec.py:42`. `FormCodec.encode`, line 42

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/codecs.form_codec.md:118, trace.md:120. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 4dc6fc8.

## Fix

Import `Mapping` from `collections.abc` at run time and test it:

    if not isinstance(value, Mapping):

**Trade-offs and behavior changes:**

Non-`dict` mappings are now written where they raised. Compared on `dict`, `list`, `str`, `None` and three other mapping types: nothing else changed. With the fix alone: `tests` folder 1603 passed, 1 skipped (3.14) and 1601 passed, 3 skipped (3.12); ruff and mypy clean.

## Test

`assert FormCodec().encode(MappingProxyType({"a": 1})) == b"a=1"`. Fails today, passes with the fix.

The hunt named no test file. `endpoint/tests/test_formats.py` is where tests of this code are now.

## Verified

confirmed -- reproduced; the fix alone passes
