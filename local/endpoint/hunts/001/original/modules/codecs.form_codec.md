# codecs.form_codec
Verdict: minor changes
Verified: 2026-12-23, 3 confirmed, 1 revised, 0 rejected

## codecs.form_codec-01: The class docstring says Rails reads `parent[0]` as a list, and it does not
- Verdict:   confirmed -- Rack 3.1.8 treats only `[]` as an array, any other bracket as a hash key; the Rails claim in the docstring of a public class is wrong
- Final severity: medium
- Where:     `FormCodec` docstring, lines 31-32
- Type:      contract
- Severity:  medium
- Problem:   The docstring says a list becomes `parent[0]`, "which is the convention Stripe, PHP and Rails share". Rails (through Rack) reads `tags[0]=a` as a mapping `{"0" => "a"}`, not as a list. A client for a Rails API that trusts the sentence sends every list in the wrong shape. This is a public class. `FormCodec` cannot send the Rails form `tags[]=a&tags[]=b` either, because dictionary keys are unique, so such a client needs its own codec or a `bytes` body.
- Evidence:  Rails Guides, "Hash and Array Parameters": "To send an array of values, append an empty pair of square brackets `[]` to the key name" (https://guides.rubyonrails.org/action_controller_overview.html). Rack 3.1.8, `lib/rack/query_parser.rb`, `_normalize_params` (https://github.com/rack/rack/blob/v3.1.8/lib/rack/query_parser.rb). For `tags[0]`, `k = "tags"` and `after = "[0]"` (lines 106-109). `[0]` is not `[]`, so the last branch runs (lines 157-160): `params[k] ||= make_params`, a hash, with key `"0"`. Ruby is not installed here, so this is read from the source and not run.
- Fix:       Correct the sentence:

      A nested mapping becomes ``parent[key]`` and a list becomes
      ``parent[0]``, which Stripe and PHP read as a list. Rails reads
      ``parent[0]`` as a mapping keyed ``"0"``, not as a list.

- Trade-off: None. Only the docstring changes. With the fix alone: `tests` folder 1603 passed, 1 skipped (3.14) and 1601 passed, 3 skipped (3.12); ruff (`src`, `tests`) and mypy clean.
- Test:      A docstring cannot be tested. The wire form is already pinned by `test_a_body_is_written_in_its_declared_format`.

## codecs.form_codec-02: `decode` replaces escaped bytes with U+FFFD and ignores the charset for them
- Verdict:   revised -- the silent U+FFFD is real; honouring the charset is not the smallest or safest fix, as the WHATWG form standard reads escapes as UTF-8 and the proposed fix turns a UTF-8 escape under a Latin-1 label, right today, into mojibake
- Final severity: low
- Correction: Keep UTF-8 and only stop replacing. Import `ResponseDecodingError`:
  ```python
  try:
      return dict(parse_qsl(
          text, keep_blank_values=True, errors="strict",
      ))
  except UnicodeDecodeError as exc:
      raise ResponseDecodingError(
          "response body has an escaped byte that is not UTF-8",
      ) from exc
  ```
  A Latin-1 escape then raises instead of losing the letter; nothing that reads correctly today changes. Test: `decode(b"a=%C3%A9", "us-ascii")` gives the letter, `decode(b"a=%E9", "latin-1")` raises. Tried alone: passes the suite, ruff and mypy.
- Decision: Is a server that escapes in its declared charset worth supporting? If so, take the reviewer's fix and accept the mojibake row.
- Where:     `FormCodec.decode`, lines 35-38
- Type:      bug
- Severity:  low
- Problem:   Settles codecs.base-E5, which is right. `parse_qsl` runs with its defaults, `encoding="utf-8"` and `errors="replace"`. So `charset` never reaches a `%XX` escape, which is where a form body carries every non-ASCII byte. A server that declares `ISO-8859-1` and sends `name=Ren%E9` gives the caller `'Ren\ufffd'` with no error. The letter is lost. A bad escape under UTF-8 is lost the same way, although `Codec.decode` says it raises `ResponseDecodingError` for content that is not valid. Low, because no example client reads a form response and I found no named API that needs it.
- Evidence:  Python documents the two defaults: https://docs.python.org/3.12/library/urllib.parse.html#urllib.parse.parse_qsl. Through a client, on 3.12 and 3.14:

      from endpoint import Client
      from endpoint.testing import MockTransport, Route

      class Api(Client):
          HOST = "https://api.test"

      t = MockTransport([Route("GET", "/", content=b"name=Ren%E9", headers={
          "Content-Type": "application/x-www-form-urlencoded; charset=ISO-8859-1"})])
      print(ascii(Api(transport=t).request("GET", "/", dict)))
      # {'name': 'Ren\ufffd'}

  `FormCodec().decode(b"a=%E9")` and `FormCodec().decode(b"a=%FF", "utf-8")` both return `{'a': '\ufffd'}`.
- Fix:       Decode the escapes in the body's charset, strictly. Import `codecs` and `ResponseDecodingError`.

      text  = decode_text(content, charset)
      named = charset or "utf-8"
      # An escaped byte is in the body's charset. An ASCII label names
      # no byte above 127, so UTF-8 is assumed there.
      ascii_only = codecs.lookup(named).name == "ascii"
      try:
          return dict(parse_qsl(
              text,
              keep_blank_values=True,
              encoding="utf-8" if ascii_only else named,
              errors="strict",
          ))
      except UnicodeError as exc:
          raise ResponseDecodingError(
              f"response body is not valid {named}",
          ) from exc

- Trade-off: These differ from today (old and new compared on 18 inputs; the rest were equal):

  | Body and charset | Today | With the fix |
  |---|---|---|
  | `a=%E9`, `latin-1` or `windows-1252` | `'\ufffd'` | `'é'` |
  | `a=%80`, `cp1252` | `'\ufffd'` | `'€'` |
  | `a=%E9` with no charset, `a=%FF` with `utf-8` | `'\ufffd'` | `ResponseDecodingError` |
  | `a=%81` with `cp1252`, `a=%E9` with `shift_jis` | `'\ufffd'` | `ResponseDecodingError` |
  | `a=%C3%A9`, `latin-1` | `'é'` | `'Ã©'` |
  | UTF-16 body holding `%C3%A9`, `utf-16` | `'é'` | `'\ua9c3'` |

  The fifth row is a real cost: a server that labels its body `ISO-8859-1` but escapes UTF-8 reads correctly today and would not after the fix. The WHATWG form parser always reads escapes as UTF-8. If that server is judged more likely than a Latin-1 one, keep `encoding="utf-8"` and add only `errors="strict"`. An error body with a bad escape would give `error_body` `None` where today it gives a mapping holding U+FFFD (`decode_error` catches it). No signature changes. With the fix alone: `tests` folder 1603 passed, 1 skipped (3.14) and 1601 passed, 3 skipped (3.12); ruff and mypy clean. Time per call, before and after: 3 plain pairs 4.3 to 4.5 µs (3.12) and 4.4 to 4.7 µs (3.14); 20 escaped pairs 78 to 81 µs and 84 to 82 µs. That is within a few per cent.
- Test:      Fails today, passes with the fix:

      def test_an_escaped_byte_is_read_in_the_named_charset():
          assert FormCodec().decode(b"a=%E9", "latin-1") == {"a": "\u00e9"}
          assert FormCodec().decode(b"a=%C3%A9", "us-ascii") == {"a": "\u00e9"}
          with pytest.raises(ResponseDecodingError, match="utf-8"):
              FormCodec().decode(b"a=%E9")

## codecs.form_codec-03: `encode` lets `UnicodeEncodeError` out
- Verdict:   confirmed -- reproduced; the fix alone passes
- Final severity: low
- Where:     `FormCodec.encode`, line 53
- Type:      contract
- Severity:  low
- Problem:   Settles the `FormCodec` half of codecs.base-E3, which is right. `Codec.encode` says it raises `RequestEncodingError` for a value the format cannot carry. A lone surrogate in a key or a value raises `UnicodeEncodeError` from `urlencode`, outside any `try`. Only direct use of the codec sees it. A call through a client is converted by `encode_body`.
- Evidence:  On 3.12 and 3.14, `FormCodec().encode({"a": "\ud800"})` and `FormCodec().encode({"\ud800": 1})` raise `UnicodeEncodeError: 'utf-8' codec can't encode character '\ud800' in position 0: surrogates not allowed`.
- Fix:       Use the same message as `encode_body`, so a call through a client reads as it does now:

      try:
          return urlencode(pairs).encode("ascii")
      except UnicodeEncodeError as exc:
          raise RequestEncodingError(
              f"the body cannot be written as {exc.encoding}: {exc.reason}",
          ) from exc

- Trade-off: A direct caller that catches `UnicodeEncodeError` or `ValueError` around `FormCodec.encode` would no longer catch it. Through a client the class and message are the same (run before and after). No other input tried changed. With the fix alone: `tests` folder 1603 passed, 1 skipped (3.14) and 1601 passed, 3 skipped (3.12); ruff and mypy clean.
- Test:      Fails today, passes with the fix:

      with pytest.raises(RequestEncodingError, match="surrogates"):
          FormCodec().encode({"a": "\ud800"})

## codecs.form_codec-04: `encode` refuses a mapping and says it must be a mapping
- Verdict:   confirmed -- reproduced; the fix alone passes
- Final severity: low
- Where:     `FormCodec.encode`, line 42
- Type:      contract
- Severity:  low
- Problem:   The check is `isinstance(value, dict)`. A `MappingProxyType`, `UserDict` or `ChainMap` is refused with "a form body must be a mapping, got mappingproxy". The same mapping one level down is accepted, because `flatten_pairs` tests `Mapping`. Only direct use of the codec meets this.
- Evidence:  On 3.14:

      FormCodec().encode(MappingProxyType({"a": 1}))
      # RequestEncodingError: a form body must be a mapping, got mappingproxy
      FormCodec().encode({"m": MappingProxyType({"a": 1})})
      # b'm%5Ba%5D=1'

- Fix:       Import `Mapping` from `collections.abc` at run time and test it:

      if not isinstance(value, Mapping):

- Trade-off: Non-`dict` mappings are now written where they raised. Compared on `dict`, `list`, `str`, `None` and three other mapping types: nothing else changed. With the fix alone: `tests` folder 1603 passed, 1 skipped (3.14) and 1601 passed, 3 skipped (3.12); ruff and mypy clean.
- Test:      `assert FormCodec().encode(MappingProxyType({"a": 1})) == b"a=1"`. Fails today, passes with the fix.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 38 | `keep_blank_values=False` | full `tests` | caught (2 tests) | Covered |
| 2 | 37 | `decode` ignores `charset` | full `tests` | caught (1 test) | Covered |
| 3 | 38 | A repeated key keeps its first value | full `tests` | caught (1 test) | Covered |
| 4 | 38 | `decode` returns the list of pairs | full `tests` | caught (2 tests) | Covered |
| 5 | 37 | `content.decode(charset or 'utf-8')` in place of `decode_text` | full `tests` | caught (1 test) | Covered |
| 6 | 42 | No mapping check | full `tests` | caught (1 test) | Covered |
| 7 | 43 | The mapping check raises `RequestValidationError` | full `tests` | caught (1 test) | Covered |
| 8 | 44 | Type name dropped from the message | full `tests` | survived | Does not matter: the wording of one detail. The class and "mapping" are tested. |
| 9 | 53 | No flattening: `urlencode(value)` | full `tests` | caught (5 tests) | Covered |
| 10 | 48 | Only the first entry is encoded | full `tests` | caught (3 tests) | Covered |
| 11 | 52 | `RequestValidationError` is re-raised unchanged | full `tests` | caught (1 test) | Covered |
| 12 | 52 | The message is replaced | full `tests` | caught (1 test) | Covered |
| 13 | 52 | `from None` in place of `from exc` | full `tests` | survived | Does not matter: the message already carries the whole text of the cause. |
| 14 | 53 | Pairs are sorted | full `tests` | survived | Does not matter: nothing in the module reorders, and a test of field order would only guard against someone adding a sort. |
| 15 | 53 | Spaces as `%20` in place of `+` | full `tests` | caught (1 test) | Covered |
| 16 | 53 | `encode` returns `str` | full `tests` | caught (4 tests) | Covered |
| 17 | 53 | `encode("ascii")` to `encode("utf-8")` | full `tests` | survived | Equivalent: the output of `urlencode` is ASCII. |
| 18 | 24 | `FORM_MEDIA` value changed | full `tests` | caught (4 tests) | Covered |

The unmutated copy passed (1603 passed, 1 skipped). A copy that raised on import of this module failed the run, so the tests used the copy.

## Considered and kept
- `encode` writes UTF-8 even when the request's `Content-Type` names another charset. `encode_body` says the named charset is used for a `text` type only, and the form standard is UTF-8.
- A repeated key keeps its last value. The docstring says so.
- `decode` accepts any text, so an HTML page labelled as a form becomes one odd key. Every string parses as a form, and `strict_parsing=True` would refuse bodies that work, such as `a&b=1`.
- An empty list or mapping sends nothing. `encode_collection` states the rule: no API reads an empty repeat as a value.
- `None` is sent as `name=`. `flatten_pairs` says form APIs read that as clearing a field, and `tests/test_declarations.py` pins it.
- The comprehension at lines 47-50 looks like a copy of `flatten_pairs`. It is needed: the top level has no parent name, so passing the whole mapping would write `[a]`.
- `decode` does not rebuild nesting from brackets. It is not said to, and `test_a_form_reads_back_to_its_bracketed_names` pins the flat names.
- `.encode("ascii")` is safe: `urlencode` escapes every non-ASCII byte.
- codecs.base-E3 and codecs.base-E5 are both right for this module. They are findings -03 and -02.

## Unproven
- A `charset` such as `punycode` or `utf-16` on a form response. No server is known to send one, so the UTF-16 row in -02 is not a finding of its own.
