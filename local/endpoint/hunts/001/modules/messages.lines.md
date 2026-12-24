# Module: messages.lines

- Stage: verified
- File: endpoint/src/endpoint/messages/lines.py

## messages.lines-01: A charset that does not give text leaks a raw exception from iter_lines

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/lines.py:28-37`, `endpoint/src/endpoint/messages/lines.py:50-53`. `LineReader.__init__`, lines 28-37; `LineReader.feed`, lines 50-53
- Files: `endpoint/src/endpoint/messages/lines.py`, `endpoint/tests/test_lines.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`codecs.lookup` also finds codecs that are not text encodings (`base64`, `hex`, `rot13`, `zip`, `bz2`). The server picks the charset. `iter_lines` then raises `TypeError`, `binascii.Error`, `zlib.error` or `OSError`. `undefined` raises a bare `UnicodeError`. The class and `iter_lines` promise `ResponseDecodingError`, so `except EndpointError` misses it. `Response.text()` refuses `base64` and the others correctly.

### Evidence

`probe.py`, same output on 3.12 and 3.14:
```python
from endpoint import Response, Stream
for cs in ("base64", "hex", "rot13", "zip", "bz2", "undefined"):
    head = Response(200, {"content-type": f"text/plain; charset={cs}"})
    try:
        list(Stream(head, [b"YWI=\n"], lambda: None).iter_lines())
    except BaseException as e:
        print(cs, type(e).__name__, e)
```
```
base64 TypeError decoder should return a string result, not 'bytes'
hex Error Odd-length string                     (binascii.Error)
rot13 TypeError descriptor 'translate' for 'str' objects doesn't apply to a 'bytes' object
zip error Error -3 while decompressing data: incorrect header check   (zlib.error)
bz2 OSError Invalid data stream
undefined UnicodeError undefined encoding
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/lines.py:27-38`:

```python
        self.partial: list[str] = []
        try:
            codec = codecs.lookup(self.charset)
        except LookupError as exc:
            raise self.failure() from exc

        # A byte order mark before UTF-8 text is dropped.
        name  = "utf-8-sig" if codec.name == "utf-8" else self.charset
        plain = codecs.getincrementaldecoder(name)()

        self.decoder = IncrementalNewlineDecoder(plain, translate=True)

```

`endpoint/src/endpoint/messages/lines.py:49-54`:

```python
            text = self.decoder.decode(chunk, final)
        except UnicodeDecodeError as exc:
            raise self.failure() from exc

        first, *others = text.split("\n")
        self.partial.append(first)
```

### Context

- **Callers:** `LineReader` is used at `endpoint/src/endpoint/messages/async_stream.py:77`, `endpoint/src/endpoint/messages/stream.py:73`. Found by searching for the name.
- **Related findings:** messages.lines-02.

### Fix

**The verifier's correction. It wins over the first proposal below:**

This finding owns only the `__init__` change. The `feed` change belongs to messages.lines-02 and is not needed here: the `__init__` change alone gives `ResponseDecodingError` for all six codecs, and for `uu` and `quopri`. Catch `ValueError` instead of `UnicodeError` (its parent), so a charset holding a NUL is refused too, by the same rule as messages.lines-E1 (now messages.text-01):
```python
try:
    codec = codecs.lookup(self.charset)
    # Refuses a codec such as base64, which does not give text.
    "".encode(self.charset)
except (ValueError, LookupError) as exc:
    raise self.failure() from exc
```

**First proposal:**

in `__init__`, refuse a codec that does not give text (`str.encode` does this with a `LookupError`):
```python
try:
    codec = codecs.lookup(self.charset)
    # Refuses a codec such as base64, which does not give text.
    "".encode(self.charset)
except (LookupError, UnicodeError) as exc:
    raise self.failure() from exc
```
and in `feed` catch `UnicodeError` instead of `UnicodeDecodeError` (also needed by -02).
Tried in a copy: all six raise `ResponseDecodingError`; the full `tests` suite passes on 3.12 and 3.14; ruff passes.

**Trade-offs and behavior changes:**

none for the public API. A real text encoding behaves as before.

### Test

in `tests/test_lines.py` (8 cases fail now, pass with the fix):
```python
@pytest.mark.parametrize("charset", ["base64", "rot13", "zip", "undefined"])
def test_a_charset_that_reads_no_text_is_an_endpoint_error(mode, charset):
    kind = f"text/plain; charset={charset}"
    with pytest.raises(ResponseDecodingError, match="not valid"):
        read_lines(mode, [b"a\n"], kind)
```

### Verified

revised -- real on 3.12 and 3.14, and every listed codec escapes; the fix is split so each change has one owner, and also takes a NUL

## messages.lines-02: UTF-16 or UTF-32 without a byte order mark: raw UnicodeError on 3.12, and text() reads what iter_lines refuses

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/lines.py:50-53`. `LineReader.feed`, lines 50-53
- Files: `endpoint/src/endpoint/messages/lines.py`, `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

With `charset=utf-16` (or `utf-32`) and no byte order mark, the incremental decoder raises a plain `UnicodeError` on 3.12, not `UnicodeDecodeError`. It escapes `iter_lines` as is. On 3.14 it is a `ResponseDecodingError`. `Response.text()` reads the same bytes without complaint, so the two ways of reading one body disagree.

### Evidence

```python
from endpoint import Response, Stream
body = "a\nb".encode("utf-16-le")
head = Response(200, {"content-type": "text/plain; charset=utf-16"}, content=body)
print(repr(head.text()))
list(Stream(head, [body], lambda: None).iter_lines())
```
```
3.12: 'a\nb'  then  builtins.UnicodeError: UTF-16 stream does not start with BOM
3.14: 'a\nb'  then  ResponseDecodingError: response body is not valid utf-16
```
`utf-32` gives the same pair.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/lines.py:49-54`:

```python
            text = self.decoder.decode(chunk, final)
        except UnicodeDecodeError as exc:
            raise self.failure() from exc

        first, *others = text.split("\n")
        self.partial.append(first)
```

### Context

- **Callers:** `LineReader` is used at `endpoint/src/endpoint/messages/async_stream.py:77`, `endpoint/src/endpoint/messages/stream.py:73`. Found by searching for the name.

### Fix

`except UnicodeError as exc:` in `feed`. Tried in a copy: both versions raise `ResponseDecodingError`; the suite passes.

**Trade-offs and behavior changes:**

`iter_lines` still refuses a body `text()` accepts. Making it accept one means choosing a byte order when there is no mark (`bytes.decode` takes the machine's; RFC 2781 says big-endian). That is more code for a rare case, so it is not proposed.

### Test

(fails on 3.12 now, passes with the fix)
```python
@pytest.mark.parametrize("charset", ["utf-16", "utf-32"])
def test_a_missing_byte_order_mark_is_an_endpoint_error(mode, charset):
    kind = f"text/plain; charset={charset}"
    with pytest.raises(ResponseDecodingError, match="not valid"):
        read_lines(mode, [b"a\0\0\0"], kind)
```

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

confirmed -- reproduced: raw `UnicodeError` on 3.12 only, `ResponseDecodingError` on 3.14. Owns the `except UnicodeError` change in `feed`, which `punycode` on 3.12 needs too

## messages.lines-03: No test drops the byte order mark when the header names UTF-8

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/lines.py:34`. `LineReader.__init__`, line 34; `tests/test_lines.py`
- Files: `endpoint/tests/test_lines.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The only BOM case sends no charset. A change that compares the written name, not the codec's, passes every test and leaves `\ufeff` on the first line for `charset=UTF-8`, which is what servers usually send.

### Evidence

in a copy, `codec.name == "utf-8"` changed to `self.charset == "utf-8"`. The full `tests` suite on 3.14: `1603 passed, 1 skipped`, the same as unmutated. The mutant's output:
```
text/plain ['a']
text/plain; charset=UTF-8 ['\ufeffa']
text/plain; charset=utf8 ['\ufeffa']
```
Eight other mutations of the module were all caught.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 34 | `codec.name == "utf-8"` to `self.charset == "utf-8"` | full `tests`, 3.14 | survived (1603 passed, 1 skipped) | messages.lines-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/lines.py:33-35`:

```python
        # A byte order mark before UTF-8 text is dropped.
        name  = "utf-8-sig" if codec.name == "utf-8" else self.charset
        plain = codecs.getincrementaldecoder(name)()
```

### Context

- **Callers:** `LineReader` is used at `endpoint/src/endpoint/messages/async_stream.py:77`, `endpoint/src/endpoint/messages/stream.py:73`. Found by searching for the name.

### Fix

add the test below. No source change.

**Trade-offs and behavior changes:**

none.

### Test

(passes now, fails on the mutant)
```python
def test_a_mark_is_dropped_however_utf_8_is_spelled(mode):
    kind = "text/plain; charset=UTF-8"
    assert read_lines(mode, [b"\xef\xbb\xbfa\n"], kind)[0] == ["a"]
```

### Verified

confirmed -- the mutant passes the full suite on 3.14, and the proposed test fails on it in both modes

## Considered

- The BOM rule and the error message repeat `messages/text.py` `decode_text`. The two need different decoders (whole or incremental), so a shared helper saves little. But the two copies already differ (-01). If `text.py` is changed too (see below), one helper there that returns the checked codec name would serve both.
- A line ending in a lone `\r` at the end of a chunk is held until the next chunk. It must be, to tell `\r` from `\r\n`. This is `IncrementalNewlineDecoder`'s behaviour and only delays `\r`-only streams.
- `text.split("\n")`, not `splitlines()`: `\u2028` and the like must stay inside a line. A test checks it.
- `partial` keeps pieces in a list and joins once, so a long line in many chunks is not quadratic.
- No limit on line length. The caller chose line reading, and `read()` has no limit either.
- A NUL inside the charset raises `ValueError` from `codecs.lookup`. A real HTTP parser does not let a NUL into a header, so only a hand-built response can do it.
- `charset`, `partial`, `decoder` and `failure` have no leading underscore although only this class uses them. The class is internal, so this is cosmetic.

Every mutation tried is in `../original/modules/messages.lines.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* None for this module. Outside it, for the `messages.text` reviewer: `decode_text` lets a bare `UnicodeError` out for `charset=undefined` (3.12 and 3.14) and for `punycode` with bad input (3.12). It catches only `UnicodeDecodeError` and `LookupError`.
  - Verifier: this is now messages.lines-E1 (now messages.text-01), which owns the change.
