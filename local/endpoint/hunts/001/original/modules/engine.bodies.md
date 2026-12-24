# engine.bodies
Verdict: minor changes
Verified: 2026-12-23, 3 confirmed, 0 revised, 0 rejected

## engine.bodies-01: A codec that does not write UTF-8 for a `text/` type leaks `UnicodeDecodeError`
- Verdict:   confirmed -- reproduced on 3.12 and 3.14, also with `charset=latin-1` when the codec wrote latin-1; the fix alone passes `tests` and `examples`
- Final severity: low
- Where:     `encode_body`, lines 66 and 74
- Type:      bug
- Severity:  low
- Problem:   This is Elsewhere codecs.base-E1. The docstring promises `RequestEncodingError`. Line 66 decodes the codec's output as UTF-8, but only `UnicodeEncodeError` is caught. A caller's `except EndpointError` misses it. Only a hand-written codec can cause this.
- Evidence:  Script, 3.14:

        class Latin:
            def encode(self, v): return "café".encode("latin-1")
            def decode(self, c, ch=None): return c
        class A(Client): CODECS = {"text/x": Latin()}
        a = A(host="https://a.test", transport=MockTransport([Route.json("POST", "/x", {})]))
        a.request("POST", "/x", dict, body={"a": 1}, media_type="text/x; charset=utf-8")

        UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9 in position 3: unexpected end of data

- Fix:       In `encode_body`:

        except (UnicodeEncodeError, UnicodeDecodeError) as exc:

    Tried alone: 1603 passed, ruff and mypy clean. The script then raises `RequestEncodingError: the body cannot be written as utf-8: unexpected end of data`.
- Trade-off: The exception class changes from `UnicodeDecodeError` to `RequestEncodingError`. Code that caught the former, or `ValueError`, around a call should be checked. Checked: the other charset messages (`idna`, `rot13`) are unchanged.
- Test:      A codec as above, asserting `pytest.raises(RequestEncodingError)`.

## engine.bodies-02: A model's `bytes` field in a multipart body is not sent as a file
- Verdict:   confirmed -- reproduced for both adapters. Stripe's reference for `POST /v1/files` asks for `file` as a multipart file, so a named API meets it; the text change passes the docs tests
- Final severity: medium
- Decision: Is it enough to document this, or should a model in a multipart body be refused or read field by field? With text alone, `MsgspecAdapter` still uploads base64 with no error.
- Where:     `encode_parts`, lines 79-95; `docs/operations.md` line 121
- Type:      contract
- Severity:  medium
- Problem:   The docstring says a model gives a part for each field, and the guide says `bytes` are files. A model goes through JSON first, so its `bytes` field is never a file. With `MsgspecAdapter` the field is uploaded as base64 text, with no error. With `PydanticAdapter` it is a plain field, and binary content raises. An SDK that declares an upload such as Stripe's `POST /v1/files` (`purpose` and `file`) as a model sends the wrong content.
- Evidence:  Script, 3.14 (msgspec 0.23.0, pydantic 2.14.4):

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

- Fix:       Say it. Keeping file fields as bytes would need a new adapter method, which is too much for this. Add to the `encode_parts` docstring:

        A model's fields are read as its adapter writes them to JSON, so a `bytes` field is not a file. Pass a mapping to upload one.

    and after the multipart paragraph in `docs/operations.md`:

        A model is read as its adapter writes it to JSON, so its `bytes` fields are not files. Pass a mapping to upload one.

    Tried alone (docstring and guide): 1603 passed, ruff and mypy clean.
- Trade-off: None in behavior: only text changes. The silent base64 upload stays possible.
- Test:      None for text. A test sending a mapping with `bytes` already covers the advised way.

## engine.bodies-03: No test covers a text body under JSON, a model sent through a codec, or another multipart type
- Verdict:   confirmed -- all three mutants pass the full suite on 3.14, and each proposed test fails on its own mutant
- Final severity: low
- Where:     `encode_body`, lines 53, 61 and 64
- Type:      test
- Severity:  low
- Problem:   Three changes to `encode_body` pass the whole suite. A `str` body under `application/json` could be sent unquoted. A codec could be given a model instead of plain values. `multipart/mixed` could be sent as `form-data`.
- Evidence:  Mutations 2, 5 and 6 below survived the full `tests` folder.
- Fix:       Add the tests below. No source change.
- Trade-off: None: tests only. All pass on the unchanged source on 3.12 and 3.14.
- Test:      With `client(*routes)` returning a `Client(host="https://a.test/api", transport=MockTransport(routes))` and that transport:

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

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 50 | `value is None: /         return None, None` to `value is None: /         return b'', None` | full `tests` | caught |  |
| 2 | 53 | `media == "multipart/form-data"` to `media.startswith("multipart/")` | full `tests` | survived | engine.bodies-03 |
| 3 | 55 | `if isinstance(value, bytes): /         return value, None` to `if False: /         return value, None` | full `tests` | caught |  |
| 4 | 59 | `media.startswith("text/")` to `False` | full `tests` | caught |  |
| 5 | 61 | `isinstance(value, str) and is_text` to `isinstance(value, str)` | full `tests` | survived | engine.bodies-03 |
| 6 | 64 | `codec.encode(to_builtins(runtime, value))` to `codec.encode(value)` | full `tests` | survived | engine.bodies-03 |
| 7 | 65 | `is_text and read_charset(label) is not None` to `False` | full `tests` | caught |  |
| 8 | 68 | `media.endswith(("/json", "+json"))` to `media.endswith("/json")` | full `tests` | caught |  |
| 9 | 68 | `media.endswith(("/json", "+json"))` to `True` | full `tests` | caught |  |
| 10 | 74 | `except UnicodeEncodeError as exc:` to `except ZeroDivisionError as exc:` | full `tests` | caught |  |
| 11 | 87 | `or isinstance(value, (str, Mapping))):` to `):` | full `tests` | caught |  |
| 12 | 89 | `value = built if isinstance(built, dict) else value` to `value = built` | full `tests` | survived | Matters only for a single value, such as a date, as a whole multipart body. No caller or example sends one. |
| 13 | 90 | `{"file": value}` to `{"data": value}` | full `tests` | caught |  |
| 14 | 99 | `read_charset(label) or "utf-8"` to `"utf-8"` | full `tests` | caught |  |
| 15 | 102 | `except LookupError as exc:` to `except ZeroDivisionError as exc:` | full `tests` | caught |  |
| 16 | 115 | `return json.loads(runtime.adapter.encode(value))` to `return value` | full `tests` | caught |  |

## Considered and kept
- `to_builtins` encodes to JSON and parses it back. The docstring gives the reason: aliases, omitted fields and date formats then match the JSON body. It runs only for a codec body, a model multipart body and a spread query.
- A multipart body whose fields are all `None` sends no body and no `Content-Type`. Nothing was left to send.
- A `str` body under a `text/` type skips the codec (line 61). That is how text reaches `text/csv` or `text/xml` unchanged.
- `bytearray` and `memoryview` bodies are refused with "pass the body as bytes". The type is stated, and the error says what to do.
- A charset such as `undefined`, or one holding a null byte, raises a raw error. Nobody writes these.

## Unproven
None.
