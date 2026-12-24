# Module: codecs.form_codec

- Stage: verified
- File: endpoint/src/endpoint/codecs/form_codec.py

## codecs.form_codec-01: Calling the form codec yourself writes an enum key as `Op.GTE`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/codecs/form_codec.py:59`, `FormCodec.encode`
- Files: `endpoint/src/endpoint/codecs/form_codec.py`, `endpoint/src/endpoint/messages/__init__.py`, `endpoint/tests/test_codecs.py`
- Depends: none
- After: none
- Question: Write a top-level form key as a nested one is written? Today a direct call to the codec writes Python's own text, such as `Op.GTE`, `True` or `None`. The fix sends another name for an enum, boolean or `datetime` key, and refuses a `None` or tuple key that is accepted today; leaving it affects only direct calls. Recommended: leave it, since no client can meet it
- Note: none
- Verdict: confirmed

### Problem

Someone calls `FormCodec().encode()` directly, with a top-level key that is an enum, a boolean or `None`.

- **Actual:** the key is written with Python's own text.
- **Expected:** the text a nested key gets: `gte`, `true`, or a refusal for `None`.
- **Who meets it:** nobody found: a client turns every key into text before the codec sees the body (`engine/bodies.py`).

### Evidence

```python
from enum import Enum
from endpoint import FormCodec

class Op(Enum): GTE = "gte"

for body in ({Op.GTE: 1}, {True: 1}, {None: 1}):
    print("top:   ", FormCodec().encode(body))
    try: print("nested:", FormCodec().encode({"a": body}))
    except Exception as exc: print("nested:", type(exc).__name__)
```

```text
top:    b'Op.GTE=1'
nested: b'a%5Bgte%5D=1'
top:    b'True=1'
nested: b'a%5Btrue%5D=1'
top:    b'None=1'
nested: RequestEncodingError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

`encode` passes the top-level name straight to `flatten_pairs`, which converts only nested keys.

### Context

- **Callers:** `engine/bodies.py`, whose keys are text already
- **Same fault elsewhere:** no other codec builds names
- **Must keep working:** a body sent through a client is unchanged
- **Useful:** `key_text` in `messages/query.py`

### Fix

Pass the name through `key_text` in the same `try`, and export `key_text` from `endpoint.messages`.

```python
                pair for name, item in value.items()
                for pair in flatten_pairs(key_text(name, name), item)
```

- **Tried:** yes: the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the text of an enum, boolean or `datetime` key, and a `None` or tuple key is refused
- **Trade-offs:** a direct call with a `None` or tuple key works today and would fail
- **Rejected:** none

### Test

In `endpoint/tests/test_codecs.py`: `{Op.GTE: 1}` gives `gte=1`, and `{None: 1}` raises `RequestEncodingError`.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Nobody had tried the fix. Tried it: `gte=1` and `true=1`, `None` and a tuple are refused, and text and numbers are unchanged. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: the sketch named the key `''` in its error. `key_text` must also be exported from `endpoint.messages`, because `tests/test_layers.py` refuses an import from the module behind it, so Files has one more. The question now names a `datetime` key.

## Checked

- Every problem looked at here became a finding or proved wrong.
