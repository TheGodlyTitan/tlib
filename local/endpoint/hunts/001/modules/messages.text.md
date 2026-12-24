# Module: messages.text

- Stage: verified
- File: endpoint/src/endpoint/messages/text.py

## messages.text-01: `decode_text` lets a raw `UnicodeError` or `ValueError` escape

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/text.py:26`. `decode_text`, `messages/text.py` line 26
- Files: `endpoint/src/endpoint/messages/text.py`, `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The function promises `ResponseDecodingError` for bytes it cannot read or a charset it does not know. It catches only `UnicodeDecodeError` and `LookupError`. The `undefined` codec raises a plain `UnicodeError` (3.12 and 3.14). `punycode` with bad input does the same on 3.12. A charset holding a NUL raises `ValueError`. These escape `Response.text()`, a `str` operation, `CSVCodec.decode` and `FormCodec.decode`, so `except EndpointError` misses them. The server picks the charset, but such labels are rare. This is Elsewhere entries messages.lines-E1 (this fault) and messages.response-E1 (this fault). It owns the change that messages.response-04 waits for.

### Evidence

```python
import encodings, pkgutil, warnings
from encodings.aliases import aliases
from endpoint import ResponseDecodingError
from endpoint.messages import decode_text
warnings.simplefilter("ignore")
names = {m.name for m in pkgutil.iter_modules(encodings.__path__)} | set(aliases) | {"a\0b", "\xe9", "", "a" * 10000, "no-such"}
bodies = [b"", b"x", b"abc", b"\xff", b"\xef\xbb\xbfhi", b"\xff\xfe", b"\x00\xd8", b"YWI=\n", b"+", b"\\", b"xn--\xff", b"a" * 70, b"\x1b$)Z"]
raw = {}
for n in sorted(names):
    for b in bodies:
        try:
            decode_text(b, n)
        except ResponseDecodingError:
            pass
        except BaseException as e:
            raw.setdefault((ascii(n[:12]), type(e).__name__, str(e)[:50]), b)
for k, v in raw.items():
    print(k, v)
```

```
== 3.12
("'a\\x00b'", 'ValueError', 'embedded null character') b''
("'punycode'", 'UnicodeError', 'incomplete punicode string') b'x'
("'punycode'", 'UnicodeError', "Invalid extended code point '='") b'YWI=\n'
("'punycode'", 'UnicodeError', "Invalid extended code point '+'") b'+'
("'punycode'", 'UnicodeError', "Invalid extended code point '\\'") b'\\'
("'punycode'", 'UnicodeError', "Invalid extended code point '\x1b'") b'\x1b$)Z'
("'undefined'", 'UnicodeError', 'undefined encoding') b'x'
== 3.14
("'a\\x00b'", 'ValueError', 'embedded null character') b''
("'undefined'", 'UnicodeError', 'undefined encoding') b'x'
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/text.py:25-27`:

```python
        return content.decode("utf-8-sig" if is_utf8 else named)
    except (UnicodeDecodeError, LookupError) as exc:
        raise ResponseDecodingError(
```

### Context

- **Callers:** `decode_text` is used at `endpoint/src/endpoint/codecs/csv_codec.py:33`, `endpoint/src/endpoint/codecs/form_codec.py:37`, `endpoint/src/endpoint/messages/response.py:174`. Found by searching for the name.
- **Same fault elsewhere:** also reported as messages.lines-E1, messages.response-E1, below.
- **Related findings:** messages.response-04.

**messages.lines-E1, seen from `messages.lines`: decode_text leaks a bare UnicodeError**

`decode_text` catches only `UnicodeDecodeError` and `LookupError`. With `charset=undefined` (3.12 and 3.14), or `charset=punycode` and bad input (3.12), a bare `UnicodeError` escapes `Response.text()` and every other caller. It promises `ResponseDecodingError`. The server picks the charset.

Verdict: revised -- reproduced; the `decode_text` change is owned by messages.text-01, and must be wide enough for messages.response-E1 (this fault) as well

Verifier's note: The fix in `messages/text.py` line 26 is `except (ValueError, LookupError) as exc:`. `UnicodeError` alone would leave the `ValueError` for a charset holding a NUL. Over every codec Python ships, on 3.12 and 3.14, no raw error is left. messages.text-01 owns the change; messages.response-04 and messages.response-E1 (this fault) are fixed by it too. Test: the one written in messages.response-04.

```python
from endpoint import Response
for cs, body in (("undefined", b"a"), ("punycode", b"YWI=\n")):
    try:
        print(cs, repr(Response(200, {"content-type": f"text/plain; charset={cs}"}, content=body).text()))
    except BaseException as e:
        print(cs, f"{type(e).__module__}.{type(e).__name__}: {e}")
```
```
== 314
undefined builtins.UnicodeError: undefined encoding
punycode endpoint.errors.response.ResponseDecodingError: response body is not valid punycode
== 312
undefined builtins.UnicodeError: undefined encoding
punycode builtins.UnicodeError: Invalid extended code point '='
```

**messages.response-E1, seen from `messages.response`: `decode_text` lets a raw error out for some charsets**

`decode_text` (`messages/text.py`, line 26) promises `ResponseDecodingError` for text it cannot read or a charset it does not know. It catches only `UnicodeDecodeError` and `LookupError`. Python's `undefined` codec raises plain `UnicodeError`, and a charset name holding a NUL raises `ValueError`. Both escape, also through `Response.text()`, which makes the same promise. A `str` operation on a response labelled `charset=undefined` fails with an error that is not one of Endpoint's own. Such a label is rare. This is the cause behind messages.response-04. The change `except (ValueError, LookupError) as exc:` was tried in a copy: both errors became `ResponseDecodingError`, and the full suite passed on 3.12 and 3.14.

Verdict: revised -- reproduced, but a duplicate

Verifier's note: Fixed by messages.text-01, which owns the `decode_text` change and now includes the NUL case shown here.

```python
from endpoint.messages import decode_text
for charset in ("undefined", "a\0b"):
    try:
        decode_text(b"x", charset)
    except Exception as e:
        print(type(e).__name__, e)
```

Output, the same on 3.12 and 3.14:

```
UnicodeError undefined encoding
ValueError embedded null character
```

### Fix

**Decided when all findings were combined. This wins over the rest:**

- engine.exchange-01 also fixes engine.hops-01, and messages.text-01 fixes messages.response-04. Keep the tests of all four.
- messages.lines-E1 (this fault), messages.response-04 and messages.text-01. Chosen: messages.text-01, catching `ValueError`. Why: The narrower forms still let one error out.

**First proposal:**

`UnicodeDecodeError` and `UnicodeError` are both subclasses of `ValueError`, so line 26 becomes:

```python
    except (ValueError, LookupError) as exc:
```

Tried in a copy. The script above then prints nothing on 3.12 and 3.14. The full `tests` folder passes with the new tests (3.12: 1605 passed, 3 skipped; 3.14: 1607 passed, 1 skipped). ruff and mypy pass.

**Trade-offs and behavior changes:**

Old and new output were compared for every codec name and alias, plus a NUL name, a non-ASCII name, `""`, `None` and an unknown name, each with six bodies (2712 cases on 3.12, 2760 on 3.14). The only changes are raw `UnicodeError` or `ValueError` becoming `ResponseDecodingError`. Code that caught `ValueError` around `text()` for these charsets would no longer catch it, as is already true for ordinary bad bytes. No signature changes. Only the `except` line changes, so successful calls do the same work (100-byte body: 0.93 to 0.95 us on 3.12, 1.14 to 1.18 us on 3.14, which is noise).

### Test

In `tests/test_messages.py`. Both cases fail today and pass with the fix.

```python
@pytest.mark.parametrize("charset", ["undefined", "a\0b"])
def test_an_unusable_charset_is_a_decoding_error(charset):
    with pytest.raises(ResponseDecodingError):
        Response(200, {}, b"x").text(charset)
```

### Verified

confirmed -- rerun over every codec on 3.12 and 3.14: raw errors today, none with the fix; suite passes

## messages.text-02: No test checks that a charset is matched by codec, not by spelling

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/text.py:24-25`. `decode_text`, `messages/text.py` lines 24-25
- Files: `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The byte order mark is only tested with no charset named. Three wrong versions pass the whole suite. One compares the label text, so `charset=UTF8` or `UTF-8` keeps the mark again (a regression of I-048). One drops the mark only when no charset is named. One reads every `utf...` charset as UTF-8, so `text()` of a UTF-16 body is wrong. The code is correct today.

### Evidence

Mutations 6, 7 and 8 below: each gives `1603 passed, 1 skipped`, the same as the unmutated copy.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 6 | 24 | compare `named == "utf-8"`, not the codec name | tests | survived | messages.text-02 (its test catches it) |
| 7 | 25 | drop the mark only when no charset is named | tests | survived | messages.text-02 (its test catches it) |
| 8 | 24 | `.startswith("utf")` in place of `== "utf-8"` | tests | survived | messages.text-02 (its test catches it) |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/text.py:23-26`:

```python
    try:
        is_utf8 = codecs.lookup(named).name == "utf-8"
        return content.decode("utf-8-sig" if is_utf8 else named)
    except (UnicodeDecodeError, LookupError) as exc:
```

### Context

- **Callers:** `decode_text` is used at `endpoint/src/endpoint/codecs/csv_codec.py:33`, `endpoint/src/endpoint/codecs/form_codec.py:37`, `endpoint/src/endpoint/messages/response.py:174`. Found by searching for the name.

### Fix

Add the test below. No source change.

**Trade-offs and behavior changes:**

None. Checked: it passes on the unchanged module, and it only calls the public `Response.text`.

### Test

In `tests/test_messages.py`. Each of the three mutants fails it.

```python
@pytest.mark.parametrize("charset, content", [
    ("UTF8", b"\xef\xbb\xbfhi"),
    ("utf-16-le", "hi".encode("utf-16-le")),
])
def test_a_charset_is_known_by_its_codec_not_its_label(charset, content):
    assert Response(200, {}, content).text(charset) == "hi"
```

### Verified

confirmed -- mutations 6, 7 and 8 pass the full `tests` folder and fail the proposed test

## Considered

- messages.lines-E1 (now messages.text-01) and messages.response-E1 (now messages.text-01): both are right. See messages.text-01.
- `codecs.lookup` also finds codecs that are not text encodings (`base64`, `zip`, `rot13`). `bytes.decode` refuses them with `LookupError`, so they already give `ResponseDecodingError`. Checked by the script in -01.
- A byte order mark is kept for an explicit `utf-16-le`, `utf-16-be` or `utf-32-le`. The docstring promises to drop it only before UTF-8. `utf-16` and `utf-32` consume it themselves.
- The mark rule and the error message are repeated in `messages/lines.py`. That reader needs an incremental decoder, so a shared helper would save about two lines. The messages.lines report already covers this.
- The module holds one function. The one-job-per-module layout is a recorded decision.

Every mutation tried is in `../original/modules/messages.text.md`.

## Minor

- none

## Unproven

- none
