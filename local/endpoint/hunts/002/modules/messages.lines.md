# Module: messages.lines

- Stage: verified
- File: endpoint/src/endpoint/messages/lines.py

## messages.lines-01: A streamed text body of one or two broken bytes reads as empty instead of failing

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/lines.py:38`, `LineDecoder`
- Files: `endpoint/src/endpoint/messages/lines.py`, `endpoint/tests/test_lines.py`
- Depends: none
- After: none
- Question: Refuse a streamed body that is only the first one or two bytes of a byte order mark? Today it reads as no lines, while `text()` refuses it. Refusing makes a stream that ends quietly today raise; leaving it keeps the two ways of reading different. Recommended: refuse it, since the check is two lines and only this broken body is affected
- Note: none
- Verdict: confirmed

### Problem

A server sends only the first one or two bytes of a byte order mark, and the caller reads it by lines.

- **Actual:** no lines and no error.
- **Expected:** `ResponseDecodingError`, which `text()` raises for the same body.
- **Who meets it:** nobody: the whole body is one or two bytes, with no text in it to lose. Any longer broken body is refused.

### Evidence

```python
from endpoint import Client, Response, Stream
from endpoint.testing import MockTransport

for body in (b"\xef", b"\xef\xbb", b"\xef\xbba"):
    def answer(request):
        return Response(200, {"content-type": "text/plain"}, body, request)

    api = Client("https://h.test", transport=MockTransport(fallback=answer))
    for label, read in {
        "text()": lambda: api.request("GET", "/x", Response).text(),
        "iter_lines()": lambda: list(api.request("GET", "/x", Stream).iter_lines()),
    }.items():
        try: print(body, label, "->", read())
        except Exception as exc: print(body, label, "->", type(exc).__name__)
```

```text
b'\xef' text() -> ResponseDecodingError
b'\xef' iter_lines() -> []
b'\xef\xbb' text() -> ResponseDecodingError
b'\xef\xbb' iter_lines() -> []
b'\xef\xbba' text() -> ResponseDecodingError
b'\xef\xbba' iter_lines() -> ResponseDecodingError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

The line reader uses Python's own `utf-8-sig` incremental decoder, which drops an unfinished mark even at the end.

### Context

- **Callers:** `Stream.iter_lines` and `AsyncStream.iter_lines`
- **Same fault elsewhere:** both client modes share the decoder
- **Must keep working:** a body that starts with a whole mark
- **Useful:** `getstate()` of the decoder returns the bytes it has not used

### Fix

At the end of the body, refuse what the decoder has left over. It goes after the `try` in `feed`.

```python
        # Half a byte order mark is left over without an error.
        if final and self.decoder.getstate()[0]:
            raise self.failure()
```

- **Tried:** yes: the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** these two bodies raise
- **Trade-offs:** none
- **Rejected:** none

### Test

In `endpoint/tests/test_lines.py`: both bodies raise from `iter_lines`, in both modes.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Nobody had tried the fix. Found a smaller one: the decoder still holds the unread bytes at the end, so no new state is needed. With it all six lines of the script are `ResponseDecodingError`.
- Read five texts in every encoding Python has, in chunks of 1, 3 and 100 bytes: no valid body is refused. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: the fix, and the question. Its reason for leaving this was the new state, so the recommendation is now to fix it.

## Checked

- U-68, the first half: `iter_lines` reads a `punycode` body wrongly when it arrives in pieces (`b"bcher-fsa2k"` cut after 3 bytes gives other characters, and after 8 an error). It has one cause and one fix with U-42, so it is in messages.text-01, which changes this file too.
- U-68 names `idna` as well. That does not happen: the same text cut in the same two places is read correctly on 3.12 and 3.14. messages.text-01 refuses `idna` all the same, because it is slow.
