---
id: CONTRACT-0024
title: "A lone surrogate escapes as `UnicodeEncodeError`"
type: contract
severity: low
status: fixed
where: "src/endpoint/codecs/csv_codec.py:59"
symbol: "CSVCodec.encode"
files:
  - "src/endpoint/codecs/csv_codec.py"
  - "tests/test_codecs.py"
depends: []
after: []
known_as:
  - "HUNT-001/codecs.csv_codec-05"
question: ""
answer: ""
note: ""
commits:
  - "23fe3450a35342e9f8263ebeef78e0f53260ab2b"
duplicate_of: ""
---

## Problem

This is the `CSVCodec` half of Elsewhere entry codecs.base-E3 (now codecs.form_codec-03), confirmed. The `Codec` protocol promises `RequestEncodingError`, but the UTF-8 step is outside the `try`. Calls through a client are not affected, because `encode_body` converts the error. Only direct use of the codec sees it.

## Evidence

c.encode([{"a": "\ud800"}])
    # UnicodeEncodeError: 'utf-8' codec can't encode character '\ud800' in position 3: surrogates not allowed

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

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 16 | 58 | `ValueError` not caught | full `tests` | survived | codecs.csv_codec-05: its test covers `ValueError`. |

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/csv_codec.py:58-59`:

```python
            raise RequestEncodingError(f"cannot write CSV: {exc}") from exc
        return buffer.getvalue().encode("utf-8")
```

## Context

- **Callers:** `CSVCodec` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as codecs.base-E3, below.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_codecs.py`, `endpoint/tests/test_encoding.py`, `endpoint/tests/test_declarations.py`, `endpoint/tests/test_adapters.py`.

**codecs.base-E3, seen from `codecs.base`: `CSVCodec.encode` and `FormCodec.encode` leak `UnicodeEncodeError`**

The protocol says `encode` raises `RequestEncodingError` for a value the format cannot carry. Both public codecs raise `UnicodeEncodeError` for a lone surrogate. CSV encodes to UTF-8 outside its `try` (line 59); form calls `urlencode` outside its `try`. Calls through a client are not affected, because `encode_body` converts it. Only direct use of the codec sees it.

Verdict: confirmed -- both halves reproduced

Run on 3.12 and 3.14:

    CSVCodec().encode([{"a": "\ud800"}])   # UnicodeEncodeError
    FormCodec().encode({"a": "\ud800"})    # UnicodeEncodeError

Legacy HUNT-001/codecs.csv_codec-05 · local/endpoint/hunts/001/findings.md:207 · local/endpoint/hunts/001/modules/codecs.csv_codec.md:446

`endpoint/src/endpoint/codecs/csv_codec.py:59`. `CSVCodec.encode`, line 59

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/codecs.csv_codec.md:160, trace.md:113. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 23fe345.

## Fix

**Decided when all findings were combined. This wins over the rest:**

- The CSV fixes overlap. Write `encode` and `decode` once with all of them, not one patch after another.

**First proposal:**

Move the encoding into the `try`; `ValueError` already covers it.

        writer.writerows(rows)
        content = buffer.getvalue().encode("utf-8")
    except ...
    return content

Tested alone: `tests` 1603 passed, 1 skipped; ruff and mypy clean.

**Trade-offs and behavior changes:**

A direct caller that catches `UnicodeEncodeError` now gets `RequestEncodingError`. Through a client the class is the same and the message starts "cannot write CSV:". Valid text is unchanged.

## Test

`c.encode([{"a": "\ud800"}])` raises `RequestEncodingError`. Fails today, passes with the fix.

The hunt named no test file. `endpoint/tests/test_codecs.py` is where tests of this code are now.

## Verified

confirmed -- reproduced; only direct use of the codec sees it; the fix alone passes
