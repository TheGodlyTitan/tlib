# messages.text
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 0 revised, 0 rejected

## messages.text-01: `decode_text` lets a raw `UnicodeError` or `ValueError` escape
- Verdict:   confirmed -- rerun over every codec on 3.12 and 3.14: raw errors today, none with the fix; suite passes
- Final severity: low
- Owner: messages.text-01 (covers messages.lines-E1, messages.response-04 and messages.response-E1)
- Where:     `decode_text`, `messages/text.py` line 26
- Type:      bug
- Severity:  low
- Problem:   The function promises `ResponseDecodingError` for bytes it cannot read or a charset it does not know. It catches only `UnicodeDecodeError` and `LookupError`. The `undefined` codec raises a plain `UnicodeError` (3.12 and 3.14). `punycode` with bad input does the same on 3.12. A charset holding a NUL raises `ValueError`. These escape `Response.text()`, a `str` operation, `CSVCodec.decode` and `FormCodec.decode`, so `except EndpointError` misses them. The server picks the charset, but such labels are rare. This is Elsewhere entries messages.lines-E1 and messages.response-E1. It owns the change that messages.response-04 waits for.
- Evidence:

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

- Fix:       `UnicodeDecodeError` and `UnicodeError` are both subclasses of `ValueError`, so line 26 becomes:

  ```python
      except (ValueError, LookupError) as exc:
  ```

  Tried in a copy. The script above then prints nothing on 3.12 and 3.14. The full `tests` folder passes with the new tests (3.12: 1605 passed, 3 skipped; 3.14: 1607 passed, 1 skipped). ruff and mypy pass.
- Trade-off: Old and new output were compared for every codec name and alias, plus a NUL name, a non-ASCII name, `""`, `None` and an unknown name, each with six bodies (2712 cases on 3.12, 2760 on 3.14). The only changes are raw `UnicodeError` or `ValueError` becoming `ResponseDecodingError`. Code that caught `ValueError` around `text()` for these charsets would no longer catch it, as is already true for ordinary bad bytes. No signature changes. Only the `except` line changes, so successful calls do the same work (100-byte body: 0.93 to 0.95 us on 3.12, 1.14 to 1.18 us on 3.14, which is noise).
- Test:      In `tests/test_messages.py`. Both cases fail today and pass with the fix.

  ```python
  @pytest.mark.parametrize("charset", ["undefined", "a\0b"])
  def test_an_unusable_charset_is_a_decoding_error(charset):
      with pytest.raises(ResponseDecodingError):
          Response(200, {}, b"x").text(charset)
  ```

## messages.text-02: No test checks that a charset is matched by codec, not by spelling
- Verdict:   confirmed -- mutations 6, 7 and 8 pass the full `tests` folder and fail the proposed test
- Final severity: low
- Where:     `decode_text`, `messages/text.py` lines 24-25
- Type:      test
- Severity:  low
- Problem:   The byte order mark is only tested with no charset named. Three wrong versions pass the whole suite. One compares the label text, so `charset=UTF8` or `UTF-8` keeps the mark again (a regression of I-048). One drops the mark only when no charset is named. One reads every `utf...` charset as UTF-8, so `text()` of a UTF-16 body is wrong. The code is correct today.
- Evidence:  Mutations 6, 7 and 8 below: each gives `1603 passed, 1 skipped`, the same as the unmutated copy.
- Fix:       Add the test below. No source change.
- Trade-off: None. Checked: it passes on the unchanged module, and it only calls the public `Response.text`.
- Test:      In `tests/test_messages.py`. Each of the three mutants fails it.

  ```python
  @pytest.mark.parametrize("charset, content", [
      ("UTF8", b"\xef\xbb\xbfhi"),
      ("utf-16-le", "hi".encode("utf-16-le")),
  ])
  def test_a_charset_is_known_by_its_codec_not_its_label(charset, content):
      assert Response(200, {}, content).text(charset) == "hi"
  ```

## Elsewhere
None.

## Mutations
Run on a full copy of the package, Python 3.14, `pytest -x tests`. The unmutated copy passes: 1603 passed, 1 skipped.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 25 | return `''` (check that the setup sees the copy) | tests | caught | setup works |
| 2 | 22 | default `latin-1` in place of `utf-8` | tests | caught | |
| 3 | 25 | always `content.decode(named)`, mark kept | tests | caught | |
| 4 | 25 | always decode as `utf-8-sig`, charset ignored | tests | caught | |
| 5 | 25 | `errors="replace"` | tests | caught | |
| 6 | 24 | compare `named == "utf-8"`, not the codec name | tests | survived | messages.text-02 (its test catches it) |
| 7 | 25 | drop the mark only when no charset is named | tests | survived | messages.text-02 (its test catches it) |
| 8 | 24 | `.startswith("utf")` in place of `== "utf-8"` | tests | survived | messages.text-02 (its test catches it) |
| 9 | 26 | `LookupError` not caught | tests | caught | |
| 10 | 26 | `UnicodeDecodeError` not caught | tests | caught | |
| 11 | 29 | `from None` in place of `from exc` | tests | survived | Does not matter: no caller reads `__cause__` of this error, and no docstring promises it |
| 12 | 28 | charset left out of the message | tests | caught | |
| 13 | 22 | only `None` defaults to UTF-8, not `""` | tests | survived | Does not matter: `read_charset` turns an empty charset into `None`, and `Response.text("")` falls back to the header's charset. Only a direct `codec.decode(content, "")` differs |

## Considered and kept
- messages.lines-E1 and messages.response-E1: both are right. See messages.text-01.
- `codecs.lookup` also finds codecs that are not text encodings (`base64`, `zip`, `rot13`). `bytes.decode` refuses them with `LookupError`, so they already give `ResponseDecodingError`. Checked by the script in -01.
- A byte order mark is kept for an explicit `utf-16-le`, `utf-16-be` or `utf-32-le`. The docstring promises to drop it only before UTF-8. `utf-16` and `utf-32` consume it themselves.
- The mark rule and the error message are repeated in `messages/lines.py`. That reader needs an incremental decoder, so a shared helper would save about two lines. The messages.lines report already covers this.
- The module holds one function. The one-job-per-module layout is a recorded decision.

## Unproven
None.
