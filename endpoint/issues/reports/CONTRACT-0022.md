---
id: CONTRACT-0022
title: "`Codec.encode` does not say a `text/` codec must return UTF-8"
type: contract
severity: low
status: fixed
where: "src/endpoint/codecs/base.py:27-35"
symbol: "Codec.encode"
files:
  - "src/endpoint/codecs/base.py"
  - "tests/test_encoding.py"
depends:
  - "BUG-0070"
after: []
known_as:
  - "HUNT-001/codecs.base-01"
question: ""
answer: ""
note: ""
commits:
  - "ea5d6e97de17fc90f8ea3d4e4538aba104813229"
duplicate_of: ""
---

## Problem

For a `text/` type whose `Content-Type` names a charset, the engine reads the codec's output as UTF-8 and writes it again in that charset (`engine/bodies.py` lines 65-66, `content.decode("utf-8")`). The protocol only says "Return plain values serialised in this format". `encode` gets no charset, so the author of a codec for one API may write that API's charset inside `encode`. The call then fails. `docs/guides/extending.md` says nothing about it either. No example client does this.

## Evidence

Run on 3.12 and 3.14:

    from endpoint import Client, CSVCodec
    from endpoint.testing import MockTransport, Route

    class Latin1CSV(CSVCodec):
        def encode(self, value):
            return super().encode(value).decode("utf-8").encode("latin-1")

    def send(label):
        class Api(Client):
            HOST = "https://api.test"
            CODECS = {"text/csv": Latin1CSV()}
        t = MockTransport([Route.json("POST", "/x", {})])
        Api(transport=t).request("POST", "/x", None, body=[{"a": "\u00e9"}], media_type=label)
        return t.last.content

    send("text/csv")                    # b'a\r\n\xe9\r\n'
    send("text/csv; charset=latin-1")   # UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9 in position 3

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/base.py:26-35`:

```python

    def encode(self, value: Any) -> bytes:
        """Return plain values serialised in this format.

        Raises
        ------
        `RequestEncodingError`
            If this format cannot carry `value`.
        """
        ...
```

## Context

- **Callers:** `Codec` is used at `endpoint/src/endpoint/clients/base.py:109`, `endpoint/src/endpoint/codecs/registry.py:22`, `endpoint/src/endpoint/codecs/registry.py:34`, `endpoint/src/endpoint/codecs/registry.py:36`, `endpoint/src/endpoint/engine/runtime.py:131`. Found by searching for the name.

Legacy HUNT-001/codecs.base-01 · local/endpoint/hunts/001/findings.md:205 · local/endpoint/hunts/001/modules/codecs.base.md:6

`endpoint/src/endpoint/codecs/base.py:27-35`. `Codec.encode`, lines 27-35

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/codecs.base.md:5, trace.md:108. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits ea5d6e9.

## Fix

Say it in the docstring:

    """Return plain values serialised in this format.

    A codec for a ``text/`` type returns UTF-8. The client writes it in
    the charset the request's ``Content-Type`` names.

    Raises
    ...

The raw error itself is codecs.base-E1 (now engine.bodies-01).

**Trade-offs and behavior changes:**

No runtime or signature change. The sentence asks a little more than the code does today: a `text/` codec that returns another charset still works when the label names no charset (first call above). Checked with the change in a copy: `tests` folder 1603 passed, 1 skipped on 3.14 and 1601 passed, 3 skipped on 3.12; ruff (`src`, `tests`) and mypy clean.

## Test

A docstring cannot be tested. The behaviour it describes is already tested in `tests/test_encoding.py` (CSV sent with `charset=latin-1`, about line 130).

## Verified

confirmed -- both calls rerun on 3.12 and 3.14 with the same output; the docstring alone passes the suite, ruff and mypy
