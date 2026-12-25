---
id: CONTRACT-0025
title: "`encode` lets `UnicodeEncodeError` out"
type: contract
severity: low
status: fixed
where: "src/endpoint/codecs/form_codec.py:53"
symbol: "FormCodec.encode"
files:
  - "src/endpoint/codecs/form_codec.py"
  - "tests/test_formats.py"
depends: []
after: []
known_as:
  - "HUNT-001/codecs.form_codec-03"
question: ""
answer: ""
note: ""
commits:
  - "ffe526df9e660980236e3a87426697c49adac1f9"
duplicate_of: ""
---

## Problem

Settles the `FormCodec` half of codecs.base-E3 (now codecs.csv_codec-05), which is right. `Codec.encode` says it raises `RequestEncodingError` for a value the format cannot carry. A lone surrogate in a key or a value raises `UnicodeEncodeError` from `urlencode`, outside any `try`. Only direct use of the codec sees it. A call through a client is converted by `encode_body`.

## Evidence

On 3.12 and 3.14, `FormCodec().encode({"a": "\ud800"})` and `FormCodec().encode({"\ud800": 1})` raise `UnicodeEncodeError: 'utf-8' codec can't encode character '\ud800' in position 0: surrogates not allowed`.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/form_codec.py:52-53`:

```python
            raise RequestEncodingError(str(exc)) from exc
        return urlencode(pairs).encode("ascii")
```

## Context

- **Callers:** `FormCodec` is used at `endpoint/src/endpoint/codecs/registry.py:28`. Found by searching for the name.
- **Same fault elsewhere:** also reported as codecs.base-E3, below.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_codecs.py`, `endpoint/tests/test_encoding.py`, `endpoint/tests/test_formats.py`.

**codecs.base-E3, seen from `codecs.base`: `CSVCodec.encode` and `FormCodec.encode` leak `UnicodeEncodeError`**

The protocol says `encode` raises `RequestEncodingError` for a value the format cannot carry. Both public codecs raise `UnicodeEncodeError` for a lone surrogate. CSV encodes to UTF-8 outside its `try` (line 59); form calls `urlencode` outside its `try`. Calls through a client are not affected, because `encode_body` converts it. Only direct use of the codec sees it.

Verdict: confirmed -- both halves reproduced

Run on 3.12 and 3.14:

    CSVCodec().encode([{"a": "\ud800"}])   # UnicodeEncodeError
    FormCodec().encode({"a": "\ud800"})    # UnicodeEncodeError

Legacy HUNT-001/codecs.form_codec-03 · local/endpoint/hunts/001/findings.md:212 · local/endpoint/hunts/001/modules/codecs.form_codec.md:199

`endpoint/src/endpoint/codecs/form_codec.py:53`. `FormCodec.encode`, line 53

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/codecs.form_codec.md:95, trace.md:119. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits ffe526d.

## Fix

Use the same message as `encode_body`, so a call through a client reads as it does now:

    try:
        return urlencode(pairs).encode("ascii")
    except UnicodeEncodeError as exc:
        raise RequestEncodingError(
            f"the body cannot be written as {exc.encoding}: {exc.reason}",
        ) from exc

**Trade-offs and behavior changes:**

A direct caller that catches `UnicodeEncodeError` or `ValueError` around `FormCodec.encode` would no longer catch it. Through a client the class and message are the same (run before and after). No other input tried changed. With the fix alone: `tests` folder 1603 passed, 1 skipped (3.14) and 1601 passed, 3 skipped (3.12); ruff and mypy clean.

## Test

Fails today, passes with the fix:

    with pytest.raises(RequestEncodingError, match="surrogates"):
        FormCodec().encode({"a": "\ud800"})

The hunt named no test file. `endpoint/tests/test_formats.py` is where tests of this code are now.

## Verified

confirmed -- reproduced; the fix alone passes
