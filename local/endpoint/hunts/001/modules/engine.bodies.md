# Module: engine.bodies

- Stage: verified
- File: endpoint/src/endpoint/engine/bodies.py

## engine.bodies-01: A codec that does not write UTF-8 for a `text/` type leaks `UnicodeDecodeError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/bodies.py:66`, `endpoint/src/endpoint/engine/bodies.py:74`. `encode_body`, lines 66 and 74
- Files: `endpoint/src/endpoint/engine/bodies.py`, `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

This is Elsewhere codecs.base-E1 (this fault). The docstring promises `RequestEncodingError`. Line 66 decodes the codec's output as UTF-8, but only `UnicodeEncodeError` is caught. A caller's `except EndpointError` misses it. Only a hand-written codec can cause this.

### Evidence

Script, 3.14:

      class Latin:
          def encode(self, v): return "café".encode("latin-1")
          def decode(self, c, ch=None): return c
      class A(Client): CODECS = {"text/x": Latin()}
      a = A(host="https://a.test", transport=MockTransport([Route.json("POST", "/x", {})]))
      a.request("POST", "/x", dict, body={"a": 1}, media_type="text/x; charset=utf-8")

      UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9 in position 3: unexpected end of data

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/bodies.py:65-67`:

```python
            if is_text and read_charset(label) is not None:
                content = encode_text(content.decode("utf-8"), label)
            return content, None
```

`endpoint/src/endpoint/engine/bodies.py:73-75`:

```python
        )
    except UnicodeEncodeError as exc:
        raise RequestEncodingError(
```

### Context

- **Callers:** `encode_body` is used at `endpoint/src/endpoint/engine/requests.py:87`. Found by searching for the name.
- **Same fault elsewhere:** also reported as codecs.base-E1, below.

**codecs.base-E1, seen from `codecs.base`: A codec that does not return UTF-8 for a `text/` type leaks `UnicodeDecodeError`**

`encode_body` promises `RequestEncodingError`, but catches only `UnicodeEncodeError` (line 74). `content.decode("utf-8")` at line 66 raises `UnicodeDecodeError`, so a caller's `except EndpointError` misses it. Only a hand-written codec can cause this.

Verdict: confirmed -- covered by engine.bodies-01, verified, which catches the `UnicodeDecodeError`

The script in codecs.base-01, second call: `UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9 in position 3: invalid continuation byte`.

### Fix

In `encode_body`:

      except (UnicodeEncodeError, UnicodeDecodeError) as exc:

  Tried alone: 1603 passed, ruff and mypy clean. The script then raises `RequestEncodingError: the body cannot be written as utf-8: unexpected end of data`.

**Trade-offs and behavior changes:**

The exception class changes from `UnicodeDecodeError` to `RequestEncodingError`. Code that caught the former, or `ValueError`, around a call should be checked. Checked: the other charset messages (`idna`, `rot13`) are unchanged.

### Test

A codec as above, asserting `pytest.raises(RequestEncodingError)`.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.12 and 3.14, also with `charset=latin-1` when the codec wrote latin-1; the fix alone passes `tests` and `examples`

## engine.bodies-02: A model's `bytes` field in a multipart body is not sent as a file

- Severity: medium
- Type: contract
- Where: `endpoint/src/endpoint/engine/bodies.py:79-95`, `endpoint/docs/operations.md:121`. `encode_parts`, lines 79-95; `docs/operations.md` line 121
- Files: `endpoint/src/endpoint/engine/bodies.py`, `endpoint/docs/operations.md`
- Depends: none
- Status: open
- Question: Is it enough to document that a `bytes` field in a model is not sent as a file? Recommended: Yes, for now. Sending it as one needs a new adapter method.
- Note: none

### Problem

The docstring says a model gives a part for each field, and the guide says `bytes` are files. A model goes through JSON first, so its `bytes` field is never a file. With `MsgspecAdapter` the field is uploaded as base64 text, with no error. With `PydanticAdapter` it is a plain field, and binary content raises. An SDK that declares an upload such as Stripe's `POST /v1/files` (`purpose` and `file`) as a model sends the wrong content.

### Evidence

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

### Cause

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

### Context

- **Callers:** `encode_parts` is used at `endpoint/src/endpoint/engine/bodies.py:54`. Found by searching for the name.

### Fix

Say it. Keeping file fields as bytes would need a new adapter method, which is too much for this. Add to the `encode_parts` docstring:

      A model's fields are read as its adapter writes them to JSON, so a `bytes` field is not a file. Pass a mapping to upload one.

  and after the multipart paragraph in `docs/operations.md`:

      A model is read as its adapter writes it to JSON, so its `bytes` fields are not files. Pass a mapping to upload one.

  Tried alone (docstring and guide): 1603 passed, ruff and mypy clean.

**Trade-offs and behavior changes:**

None in behavior: only text changes. The silent base64 upload stays possible.

### Test

None for text. A test sending a mapping with `bytes` already covers the advised way.

### Verified

confirmed -- reproduced for both adapters. Stripe's reference for `POST /v1/files` asks for `file` as a multipart file, so a named API meets it; the text change passes the docs tests

## engine.bodies-03: No test covers a text body under JSON, a model sent through a codec, or another multipart type

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/engine/bodies.py:53`, `endpoint/src/endpoint/engine/bodies.py:61`, `endpoint/src/endpoint/engine/bodies.py:64`. `encode_body`, lines 53, 61 and 64
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Three changes to `encode_body` pass the whole suite. A `str` body under `application/json` could be sent unquoted. A codec could be given a model instead of plain values. `multipart/mixed` could be sent as `form-data`.

### Evidence

Mutations 2, 5 and 6 below survived the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 2 | 53 | `media == "multipart/form-data"` to `media.startswith("multipart/")` | full `tests` | survived | engine.bodies-03 |
| 5 | 61 | `isinstance(value, str) and is_text` to `isinstance(value, str)` | full `tests` | survived | engine.bodies-03 |
| 6 | 64 | `codec.encode(to_builtins(runtime, value))` to `codec.encode(value)` | full `tests` | survived | engine.bodies-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/engine/bodies.py:52-54`:

```python
    media = bare_media(label)
    if media == "multipart/form-data":
        return None, encode_parts(runtime, value)
```

`endpoint/src/endpoint/engine/bodies.py:60-65`:

```python
    try:
        if isinstance(value, str) and is_text:
            return encode_text(value, label), None
        if codec is not None:
            content = codec.encode(to_builtins(runtime, value))
            if is_text and read_charset(label) is not None:
```

### Context

- **Callers:** `encode_body` is used at `endpoint/src/endpoint/engine/requests.py:87`. Found by searching for the name.

### Fix

Add the tests below. No source change.

**Trade-offs and behavior changes:**

None: tests only. All pass on the unchanged source on 3.12 and 3.14.

### Test

With `client(*routes)` returning a `Client(host="https://a.test/api", transport=MockTransport(routes))` and that transport:

      def test_a_text_body_under_json_is_a_json_string():
          api, t = client(Route.json("POST", "/api/x", {}))
          api.request("POST", "/x", dict, body="a")
          assert t.last.content == b'"a"'

      def test_a_codec_is_given_plain_values():
          class Item(pydantic.BaseModel):
              a: int
          t = MockTransport([Route.json("POST", "/x", {})])
          api = Client(host="https://a.test", transport=t, adapter=PydanticAdapter())
          api.request("POST", "/x", dict, body=Item(a=1), media_type=FORM_MEDIA)
          assert t.last.content == b"a=1"

      def test_only_form_data_is_sent_in_parts():
          api, _ = client()
          with pytest.raises(RequestEncodingError):
              api.request("POST", "/x", dict, body={"a": "1"}, media_type="multipart/mixed")

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- all three mutants pass the full suite on 3.14, and each proposed test fails on its own mutant

## Considered

- `to_builtins` encodes to JSON and parses it back. The docstring gives the reason: aliases, omitted fields and date formats then match the JSON body. It runs only for a codec body, a model multipart body and a spread query.
- A multipart body whose fields are all `None` sends no body and no `Content-Type`. Nothing was left to send.
- A `str` body under a `text/` type skips the codec (line 61). That is how text reaches `text/csv` or `text/xml` unchanged.
- `bytearray` and `memoryview` bodies are refused with "pass the body as bytes". The type is stated, and the error says what to do.
- A charset such as `undefined`, or one holding a null byte, raises a raw error. Nobody writes these.

Every mutation tried is in `../original/modules/engine.bodies.md`.

## Minor

- none

## Unproven

- none
