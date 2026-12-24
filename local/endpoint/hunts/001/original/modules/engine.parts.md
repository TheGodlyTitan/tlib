# engine.parts
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 1 revised, 0 rejected

## engine.parts-01: A `bytearray` or `memoryview` in a multipart tuple raises a raw `AttributeError`
- Verdict:   confirmed -- reproduced on 3.12 and 3.14, with and without a content type in the tuple; the fix alone passes `tests` and `examples`, and the test fails before it and passes after
- Final severity: low
- Where:     `encode_part`, lines 42-45; `check_file` accepts it at lines 67-69
- Type:      bug
- Severity:  low
- Problem:   This is Elsewhere messages.request-E1. A bare buffer is turned into `bytes`, but one inside `(name, content)` is not. HTTPX2 then calls `.read` on it, and the error is not an Endpoint error. `MockTransport` accepts the upload, so a test does not show it.
- Evidence:  Script, 3.14:

        c = httpx2.Client(transport=httpx2.MockTransport(lambda q: (q.read(), httpx2.Response(200, json={}))[1]))
        api = Client(host="https://a.test", transport=HTTPXTransport(c))
        for v in (bytearray(b"x"), memoryview(b"x")):
            try: api.request("POST", "/x", dict, body={"f": ("n", v)}, media_type="multipart/form-data")
            except Exception as e: print(type(e).__name__, e)

        AttributeError 'bytearray' object has no attribute 'read'
        AttributeError 'memoryview' object has no attribute 'read'

- Fix:       In `encode_part`, plus one helper:

        check_file(name, part)
        if isinstance(part, tuple):
            part = (part[0], as_bytes(part[1]), *part[2:])
        return [(name, as_bytes(part))]

        def as_bytes(content: Any) -> Any:
            """Return a buffer as `bytes`, and anything else unchanged."""
            if isinstance(content, (bytearray, memoryview)):
                return bytes(content)
            return content

    Tried alone: 1603 passed, ruff and mypy clean. Both uploads are then sent.
- Trade-off: The buffer is copied, as a bare one already is. Such a call now counts as replayable, so a retry policy may repeat it. Every file tuple is rebuilt as a plain tuple, so a tuple subclass loses its class. Checked: timing of a multipart `build_call` with a tuple did not change beyond run-to-run noise (about 11-13 us before and after).
- Test:      Fails on the snapshot, passes with the fix. A plain `==` would pass on both, so it checks the type:

        @pytest.mark.parametrize("kind", [bytearray, memoryview])
        def test_a_buffer_is_sent_as_bytes_alone_or_in_a_tuple(kind):
            t = MockTransport([Route.json("POST", "/x", {})])
            Client(host="https://a.test", transport=t).request(
                "POST", "/x", dict, body={"a": kind(b"x"), "b": ("n", kind(b"y"))},
                media_type="multipart/form-data",
            )
            (_, bare), (_, (_, held)) = t.last.files
            assert type(bare) is bytes and type(held) is bytes

## engine.parts-02: No test covers text content or an over-long file tuple
- Verdict:   revised -- both mutants pass the full suite on 3.14 and the test fails on both, but ruff refuses the test as written
- Final severity: low
- Correction: Ruff E731: `send = lambda part: ...` must be a `def send(part): ...`. Nothing else changes.
- Where:     `check_file`, lines 66 and 68
- Type:      test
- Severity:  low
- Problem:   `("n", "text")` could start being refused, and a five-item tuple could reach HTTPX2, with the suite still passing.
- Evidence:  Mutations 8 and 11 below survived the full `tests` folder.
- Fix:       Add the test. No source change.
- Trade-off: None: tests only. It passes on the unchanged source on 3.12 and 3.14.
- Test:      With `client` as in engine.bodies-03:

        def test_a_file_tuple_takes_text_and_no_more_than_four_items():
            api, t = client(Route.json("POST", "/api/x", {}))
            send = lambda part: api.request(
                "POST", "/x", dict, body={"f": part}, media_type="multipart/form-data")
            send(("n", "text"))
            with pytest.raises(RequestEncodingError):
                send(("n", b"x", "text/plain", {}, "extra"))

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 33 | `if is_collection(part) and not is_file(part):` to `if is_collection(part):` | full `tests` | caught |  |
| 2 | 35 | `if any(is_collection(each) and not is_file(each) for each in items):` to `if False:` | full `tests` | caught |  |
| 3 | 40 | `if part is None: /         return []` to `if part is None: /         return [(name, (None, ''))]` | full `tests` | caught |  |
| 4 | 45 | `bytes(part) if plain else part` to `part` | full `tests` | survived | Covered by the test in engine.parts-01. |
| 5 | 47 | `return [(name, (None, query_scalar(part)))]` to `return [(name, (None, str(part)))]` | full `tests` | caught |  |
| 6 | 58 | `(bytes, bytearray, memoryview, tuple), /     ) or` to `(bytes, tuple), /     ) or` | full `tests` | caught |  |
| 7 | 59 | `or hasattr(part, "read") /  /  / def check_file` to `def check_file` | full `tests` | caught |  |
| 8 | 66 | `if 2 <= len(part) <= 4 else None` to `if len(part) >= 2 else None` | full `tests` | survived | engine.parts-02 |
| 9 | 66 | `if 2 <= len(part) <= 4 else None` to `if len(part) == 2 else None` | full `tests` | caught |  |
| 10 | 67 | `isinstance(content, TextIOBase) or not` to `not` | full `tests` | caught |  |
| 11 | 68 | `isinstance(content, (str, bytes, bytearray, memoryview))` to `isinstance(content, (bytes, bytearray, memoryview))` | full `tests` | survived | engine.parts-02 |

## Considered and kept
- A tuple is always a file, so `("a", "b")` is not two values. The docstring and the guide say `(name, content)` tuples are files, and lists repeat a name.
- A `pathlib.Path` is sent as its text in a plain field, not uploaded. A class with its own text form is allowed by an owner decision (known.md).
- A non-text field name, filename or content type raises a raw `TypeError`. The declared types rule these out.

## Unproven
- An async file object (with an `async def read`) passes `check_file` through `hasattr(part, "read")`. An upload through `AsyncClient` with a real async file library would settle whether HTTPX2 refuses it with a clear error.
