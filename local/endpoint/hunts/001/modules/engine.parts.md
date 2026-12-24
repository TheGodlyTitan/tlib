# Module: engine.parts

- Stage: verified
- File: endpoint/src/endpoint/engine/parts.py

## engine.parts-01: A `bytearray` or `memoryview` in a multipart tuple raises a raw `AttributeError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/parts.py:42-45`, `endpoint/src/endpoint/engine/parts.py:67-69`. `encode_part`, lines 42-45; `check_file` accepts it at lines 67-69
- Files: `endpoint/src/endpoint/engine/parts.py`, `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

This is Elsewhere messages.request-E1 (this fault). A bare buffer is turned into `bytes`, but one inside `(name, content)` is not. HTTPX2 then calls `.read` on it, and the error is not an Endpoint error. `MockTransport` accepts the upload, so a test does not show it.

### Evidence

Script, 3.14:

      c = httpx2.Client(transport=httpx2.MockTransport(lambda q: (q.read(), httpx2.Response(200, json={}))[1]))
      api = Client(host="https://a.test", transport=HTTPXTransport(c))
      for v in (bytearray(b"x"), memoryview(b"x")):
          try: api.request("POST", "/x", dict, body={"f": ("n", v)}, media_type="multipart/form-data")
          except Exception as e: print(type(e).__name__, e)

      AttributeError 'bytearray' object has no attribute 'read'
      AttributeError 'memoryview' object has no attribute 'read'

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 4 | 45 | `bytes(part) if plain else part` to `part` | full `tests` | survived | Covered by the test in engine.parts-01. |

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/parts.py:41-46`:

```python
        return []
    if is_file(part):
        check_file(name, part)
        plain = isinstance(part, (bytearray, memoryview))
        return [(name, bytes(part) if plain else part)]
    try:
```

`endpoint/src/endpoint/engine/parts.py:66-70`:

```python
        content = part[1] if 2 <= len(part) <= 4 else None
    if isinstance(content, TextIOBase) or not (
        isinstance(content, (str, bytes, bytearray, memoryview))
        or hasattr(content, "read")
    ):
```

### Context

- **Callers:** `encode_part` is used at `endpoint/src/endpoint/engine/bodies.py:93`, `endpoint/src/endpoint/engine/parts.py:39`; `check_file` is used at `endpoint/src/endpoint/engine/parts.py:43`. Found by searching for the name.
- **Same fault elsewhere:** also reported as messages.request-E1, below.

**messages.request-E1, seen from `messages.request`: A `bytearray` or `memoryview` in a multipart tuple raises a raw `AttributeError`**

`check_file` (`engine/parts.py:67-70`) accepts a `(name, content)` tuple whose content is a `bytearray` or `memoryview`. `encode_part` turns a bare one into `bytes` (lines 44-45) but leaves one inside a tuple alone. HTTPX2 then calls `.read` on it, and an `AttributeError` reaches the caller that is not an Endpoint error. `MockTransport` accepts the same upload, so a test does not show it. Converting the content inside the tuple as well would solve it, and `Request.is_replayable` would then also be true for it.

Verdict: confirmed -- covered by engine.parts-01

Run on 3.12 and 3.14:
```python
import httpx2
from endpoint import Client, HTTPXTransport

def handler(q): q.read(); return httpx2.Response(200, json={})
with httpx2.Client(transport=httpx2.MockTransport(handler)) as c:
    api = Client(host="https://a.test", transport=HTTPXTransport(c))
    for v in (bytearray(b"x"), memoryview(b"x"), b"x"):
        try: print(api.request("PUT", "/x", dict, body={"f": ("n", v)}, media_type="multipart/form-data"))
        except Exception as e: print(type(e).__name__, e)
```
Output:
```
AttributeError 'bytearray' object has no attribute 'read'
AttributeError 'memoryview' object has no attribute 'read'
{}
```

### Fix

In `encode_part`, plus one helper:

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

**Trade-offs and behavior changes:**

The buffer is copied, as a bare one already is. Such a call now counts as replayable, so a retry policy may repeat it. Every file tuple is rebuilt as a plain tuple, so a tuple subclass loses its class. Checked: timing of a multipart `build_call` with a tuple did not change beyond run-to-run noise (about 11-13 us before and after).

### Test

Fails on the snapshot, passes with the fix. A plain `==` would pass on both, so it checks the type:

      @pytest.mark.parametrize("kind", [bytearray, memoryview])
      def test_a_buffer_is_sent_as_bytes_alone_or_in_a_tuple(kind):
          t = MockTransport([Route.json("POST", "/x", {})])
          Client(host="https://a.test", transport=t).request(
              "POST", "/x", dict, body={"a": kind(b"x"), "b": ("n", kind(b"y"))},
              media_type="multipart/form-data",
          )
          (_, bare), (_, (_, held)) = t.last.files
          assert type(bare) is bytes and type(held) is bytes

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.12 and 3.14, with and without a content type in the tuple; the fix alone passes `tests` and `examples`, and the test fails before it and passes after

## engine.parts-02: No test covers text content or an over-long file tuple

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/engine/parts.py:66`, `endpoint/src/endpoint/engine/parts.py:68`. `check_file`, lines 66 and 68
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`("n", "text")` could start being refused, and a five-item tuple could reach HTTPX2, with the suite still passing.

### Evidence

Mutations 8 and 11 below survived the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 8 | 66 | `if 2 <= len(part) <= 4 else None` to `if len(part) >= 2 else None` | full `tests` | survived | engine.parts-02 |
| 11 | 68 | `isinstance(content, (str, bytes, bytearray, memoryview))` to `isinstance(content, (bytes, bytearray, memoryview))` | full `tests` | survived | engine.parts-02 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/engine/parts.py:65-69`:

```python
    if isinstance(part, tuple):
        content = part[1] if 2 <= len(part) <= 4 else None
    if isinstance(content, TextIOBase) or not (
        isinstance(content, (str, bytes, bytearray, memoryview))
        or hasattr(content, "read")
```

### Context

- **Callers:** `check_file` is used at `endpoint/src/endpoint/engine/parts.py:43`. Found by searching for the name.
- **Related findings:** engine.bodies-03.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Ruff E731: `send = lambda part: ...` must be a `def send(part): ...`. Nothing else changes.

**First proposal:**

Add the test. No source change.

**Trade-offs and behavior changes:**

None: tests only. It passes on the unchanged source on 3.12 and 3.14.

### Test

With `client` as in engine.bodies-03:

      def test_a_file_tuple_takes_text_and_no_more_than_four_items():
          api, t = client(Route.json("POST", "/api/x", {}))
          send = lambda part: api.request(
              "POST", "/x", dict, body={"f": part}, media_type="multipart/form-data")
          send(("n", "text"))
          with pytest.raises(RequestEncodingError):
              send(("n", b"x", "text/plain", {}, "extra"))

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

revised -- both mutants pass the full suite on 3.14 and the test fails on both, but ruff refuses the test as written

## Considered

- A tuple is always a file, so `("a", "b")` is not two values. The docstring and the guide say `(name, content)` tuples are files, and lists repeat a name.
- A `pathlib.Path` is sent as its text in a plain field, not uploaded. A class with its own text form is allowed by an owner decision (known.md).
- A non-text field name, filename or content type raises a raw `TypeError`. The declared types rule these out.

Every mutation tried is in `../original/modules/engine.parts.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* An async file object (with an `async def read`) passes `check_file` through `hasattr(part, "read")`. An upload through `AsyncClient` with a real async file library would settle whether HTTPX2 refuses it with a clear error.
