---
id: CONTRACT-0023
title: "A body that is not a list gives a confusing error, or an empty body"
type: contract
severity: low
status: fixed
where: "src/endpoint/codecs/csv_codec.py:51-53"
symbol: "CSVCodec.encode"
files:
  - "src/endpoint/codecs/csv_codec.py"
  - "tests/test_codecs.py"
depends: []
after: []
known_as:
  - "HUNT-001/codecs.csv_codec-04"
question: ""
answer: ""
note: ""
commits:
  - "8f3b6e58023f92f04525ee66099abc0948b4b35b"
duplicate_of: ""
---

## Problem

One mapping or one string is iterated as if it were the rows. The error then says `'str' object has no attribute 'keys'`. `{}`, `""` and `b""` are sent as an empty body with no error. `FormCodec` names the wrong type clearly.

## Evidence

c.encode({"a": "1"})   # RequestEncodingError: cannot write CSV: 'str' object has no attribute 'keys'
    c.encode("a,b\r\n")    # the same
    c.encode({})           # b''
    c.encode("")           # b''

**Shared by every finding in this report:**

All evidence was run with `PYTHONPATH=<snapshot>/src` on Python 3.14 and 3.12, with the same output. Line numbers are in `codecs/csv_codec.py`. Scripts below share this header:

    from dataclasses import dataclass
    from endpoint import CSVCodec, FormCodec, Client
    from endpoint.testing import MockTransport, Route

    c = CSVCodec()

    class Api(Client):
        HOST = "https://api.test"

    def send(body):
        api = Api(transport=MockTransport([Route("POST", "/x", content=b"")]))
        api.request("POST", "/x", None, body=body, media_type="text/csv")
        return api.transport.last.content

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/csv_codec.py:50-54`:

```python
        try:
            rows = list(value)
            if not rows:
                return b""
            writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
```

## Context

- **Callers:** `CSVCodec` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_codecs.py`, `endpoint/tests/test_encoding.py`, `endpoint/tests/test_declarations.py`, `endpoint/tests/test_adapters.py`.

Legacy HUNT-001/codecs.csv_codec-04 · local/endpoint/hunts/001/findings.md:206 · local/endpoint/hunts/001/modules/codecs.csv_codec.md:355

`endpoint/src/endpoint/codecs/csv_codec.py:51-53`. `CSVCodec.encode`, lines 51-53

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/codecs.csv_codec.md:132, trace.md:112. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 8f3b6e5.

## Fix

**Decided when all findings were combined. This wins over the rest:**

- The CSV fixes overlap. Write `encode` and `decode` once with all of them, not one patch after another.

**First proposal:**

from collections.abc import Mapping
    ...
    if isinstance(value, (Mapping, str, bytes)):
        raise RequestEncodingError(
            f"a CSV body must be a list of mappings, "
            f"got {type(value).__name__}",
        )

Tested alone: `tests` 1603 passed, 1 skipped; ruff and mypy clean.

**Trade-offs and behavior changes:**

`{}`, `""` and `b""` now raise instead of sending an empty body. Other iterables, including generators, still work.

## Test

`{}`, `""` and `{"a": 1}` raise `RequestEncodingError` matching "list of mappings". Fails today, passes with the fix.

The hunt named no test file. `endpoint/tests/test_codecs.py` is where tests of this code are now.

## Verified

confirmed -- all five inputs rerun; the fix alone passes
