---
id: CONTRACT-0003
title: "A model's `bytes` field in a multipart body is not sent as a file"
type: contract
severity: medium
status: fixed
where: "src/endpoint/engine/bodies.py:79-95"
symbol: "encode_parts"
files:
  - "src/endpoint/engine/bodies.py"
  - "docs/operations.md"
depends: []
after: []
known_as:
  - "HUNT-001/engine.bodies-02"
question: "Is it enough to document that a `bytes` field in a model is not sent as a file? Recommended: Yes, for now. Sending it as one needs a new adapter method."
answer: "recommended"
note: ""
commits:
  - "47d4e64ad0f2853136f2fa0311ac2040386d7f47"
duplicate_of: ""
---

## Problem

The docstring says a model gives a part for each field, and the guide says `bytes` are files. A model goes through JSON first, so its `bytes` field is never a file. With `MsgspecAdapter` the field is uploaded as base64 text, with no error. With `PydanticAdapter` it is a plain field, and binary content raises. An SDK that declares an upload such as Stripe's `POST /v1/files` (`purpose` and `file`) as a model sends the wrong content.

## Evidence

Script, 3.14 (msgspec 0.23.0, pydantic 2.14.4):

      import httpx2, pydantic, msgspec
      from endpoint import *
      seen = []
      def handler(q):
          seen.append(q.read()); return httpx2.Response(200, json={})
      c = httpx2.Client(transport=httpx2.MockTransport(handler))
      class P(pydantic.BaseModel): file: bytes
      class M(msgspec.Struct): file: bytes
      for ad, model in ((PydanticAdapter, P(file=b"abc")), (MsgspecAdapter, M(file=b"abc")),
                        (PydanticAdapter, P(file=b"\x89PNG"))):
          class A(Client): ADAPTER = ad
          try:
              A(host="https://a.test", transport=HTTPXTransport(c)).request(
                  "POST", "/x", dict, body=model, media_type="multipart/form-data")
              print(ad.__name__, seen[-1].split(b"\r\n")[1:4])
          except Exception as e: print(ad.__name__, type(e).__name__, str(e)[:120])

      PydanticAdapter [b'Content-Disposition: form-data; name="file"', b'', b'abc']
      MsgspecAdapter [b'Content-Disposition: form-data; name="file"', b'', b'YWJj']
      PydanticAdapter RequestEncodingError cannot serialise P as JSON: 'utf-8' codec can't decode byte 0x89 in position 0: invalid utf-8

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/bodies.py:78-96`:

```python


def encode_parts(runtime: Runtime, value: Any) -> tuple[tuple[str, Any], ...]:
    """Return a multipart body's parts, in order.

    A mapping gives a part for each entry and a model one for each field.
    Anything else is sent under the name ``file``.
    """
    if not (is_collection(value) or is_file(value)
            or isinstance(value, (str, Mapping))):
        built = to_builtins(runtime, value)
        value = built if isinstance(built, dict) else value
    named: Any = value if isinstance(value, Mapping) else {"file": value}
    return tuple(
        pair for name, part in named.items()
        for pair in encode_part(name, part)
    )


```

## Context

- **Callers:** `encode_parts` is used at `endpoint/src/endpoint/engine/bodies.py:54`. Found by searching for the name.

Legacy HUNT-001/engine.bodies-02 · local/endpoint/hunts/001/findings.md:95 · local/endpoint/hunts/001/modules/engine.bodies.md:89

`endpoint/src/endpoint/engine/bodies.py:79-95`, `endpoint/docs/operations.md:121`. `encode_parts`, lines 79-95; `docs/operations.md` line 121

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/engine.bodies.md:31, trace.md:139. Raised medium, verdict confirmed, first check passed, changes src+docs, side effect -. Converted scope is historical. Legacy commits 47d4e64.

## Fix

Say it. Keeping file fields as bytes would need a new adapter method, which is too much for this. Add to the `encode_parts` docstring:

      A model's fields are read as its adapter writes them to JSON, so a `bytes` field is not a file. Pass a mapping to upload one.

  and after the multipart paragraph in `docs/operations.md`:

      A model is read as its adapter writes it to JSON, so its `bytes` fields are not files. Pass a mapping to upload one.

  Tried alone (docstring and guide): 1603 passed, ruff and mypy clean.

**Trade-offs and behavior changes:**

None in behavior: only text changes. The silent base64 upload stays possible.

## Test

None for text. A test sending a mapping with `bytes` already covers the advised way.

## Verified

confirmed -- reproduced for both adapters. Stripe's reference for `POST /v1/files` asks for `file` as a multipart file, so a named API meets it; the text change passes the docs tests
