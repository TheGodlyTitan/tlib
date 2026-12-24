# Module: codecs.form_codec

- Stage: verified
- File: endpoint/src/endpoint/codecs/form_codec.py

## codecs.form_codec-01: The class docstring says Rails reads `parent[0]` as a list, and it does not

- Severity: medium
- Type: contract
- Where: `endpoint/src/endpoint/codecs/form_codec.py:31-32`. `FormCodec` docstring, lines 31-32
- Files: `endpoint/src/endpoint/codecs/form_codec.py`, `endpoint/tests/test_formats.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring says a list becomes `parent[0]`, "which is the convention Stripe, PHP and Rails share". Rails (through Rack) reads `tags[0]=a` as a mapping `{"0" => "a"}`, not as a list. A client for a Rails API that trusts the sentence sends every list in the wrong shape. This is a public class. `FormCodec` cannot send the Rails form `tags[]=a&tags[]=b` either, because dictionary keys are unique, so such a client needs its own codec or a `bytes` body.

### Evidence

Rails Guides, "Hash and Array Parameters": "To send an array of values, append an empty pair of square brackets `[]` to the key name" (https://guides.rubyonrails.org/action_controller_overview.html). Rack 3.1.8, `lib/rack/query_parser.rb`, `_normalize_params` (https://github.com/rack/rack/blob/v3.1.8/lib/rack/query_parser.rb). For `tags[0]`, `k = "tags"` and `after = "[0]"` (lines 106-109). `[0]` is not `[]`, so the last branch runs (lines 157-160): `params[k] ||= make_params`, a hash, with key `"0"`. Ruby is not installed here, so this is read from the source and not run.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/form_codec.py:30-33`:

```python

    A nested mapping becomes ``parent[key]`` and a list becomes
    ``parent[0]``, which is the convention Stripe, PHP and Rails share.
    """
```

### Context

- **Callers:** `FormCodec` is used at `endpoint/src/endpoint/codecs/registry.py:28`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_codecs.py`, `endpoint/tests/test_encoding.py`, `endpoint/tests/test_formats.py`.

### Fix

Correct the sentence:

    A nested mapping becomes ``parent[key]`` and a list becomes
    ``parent[0]``, which Stripe and PHP read as a list. Rails reads
    ``parent[0]`` as a mapping keyed ``"0"``, not as a list.

**Trade-offs and behavior changes:**

None. Only the docstring changes. With the fix alone: `tests` folder 1603 passed, 1 skipped (3.14) and 1601 passed, 3 skipped (3.12); ruff (`src`, `tests`) and mypy clean.

### Test

A docstring cannot be tested. The wire form is already pinned by `test_a_body_is_written_in_its_declared_format`.

The hunt named no test file. `endpoint/tests/test_formats.py` is where tests of this code are now.

### Verified

confirmed -- Rack 3.1.8 treats only `[]` as an array, any other bracket as a hash key; the Rails claim in the docstring of a public class is wrong

## codecs.form_codec-02: `decode` replaces escaped bytes with U+FFFD and ignores the charset for them

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/codecs/form_codec.py:35-38`. `FormCodec.decode`, lines 35-38
- Files: `endpoint/src/endpoint/codecs/form_codec.py`, `endpoint/tests/test_formats.py`
- Depends: none
- Status: open
- Question: Support form data escaped in a charset other than UTF-8? Recommended: No. Raise an error instead of losing the letters.
- Note: none

### Problem

Settles codecs.base-E5 (this fault), which is right. `parse_qsl` runs with its defaults, `encoding="utf-8"` and `errors="replace"`. So `charset` never reaches a `%XX` escape, which is where a form body carries every non-ASCII byte. A server that declares `ISO-8859-1` and sends `name=Ren%E9` gives the caller `'Ren\ufffd'` with no error. The letter is lost. A bad escape under UTF-8 is lost the same way, although `Codec.decode` says it raises `ResponseDecodingError` for content that is not valid. Low, because no example client reads a form response and I found no named API that needs it.

### Evidence

Python documents the two defaults: https://docs.python.org/3.12/library/urllib.parse.html#urllib.parse.parse_qsl. Through a client, on 3.12 and 3.14:

    from endpoint import Client
    from endpoint.testing import MockTransport, Route

    class Api(Client):
        HOST = "https://api.test"

    t = MockTransport([Route("GET", "/", content=b"name=Ren%E9", headers={
        "Content-Type": "application/x-www-form-urlencoded; charset=ISO-8859-1"})])
    print(ascii(Api(transport=t).request("GET", "/", dict)))
    # {'name': 'Ren\ufffd'}

`FormCodec().decode(b"a=%E9")` and `FormCodec().decode(b"a=%FF", "utf-8")` both return `{'a': '\ufffd'}`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/form_codec.py:34-39`:

```python

    def decode(self, content: bytes, charset: str | None = None) -> Any:
        """Return the pairs as a mapping; a repeated key keeps its last."""
        text = decode_text(content, charset)
        return dict(parse_qsl(text, keep_blank_values=True))

```

### Context

- **Callers:** `FormCodec` is used at `endpoint/src/endpoint/codecs/registry.py:28`. Found by searching for the name.
- **Same fault elsewhere:** also reported as codecs.base-E5, below.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_codecs.py`, `endpoint/tests/test_encoding.py`, `endpoint/tests/test_formats.py`.

**codecs.base-E5, seen from `codecs.base`: `FormCodec.decode` silently replaces bad percent-encoded bytes**

The protocol says `decode` raises `ResponseDecodingError` if the content is not valid. `parse_qsl` is called with its default `errors="replace"`, so a percent-encoded byte that is not UTF-8 becomes U+FFFD with no error. The `charset` argument does not reach these bytes either. The body as a whole is checked, the escaped bytes are not.

Verdict: confirmed -- reproduced on 3.12 and 3.14

`FormCodec().decode(b"a=%E9", "latin-1")` returns `{'a': '\ufffd'}` on 3.12 and 3.14. Python documents the default: https://docs.python.org/3.12/library/urllib.parse.html#urllib.parse.parse_qsl

### Fix

**Decided when all findings were combined. This wins over the rest:**

- codecs.form_codec-02: use the corrected fix. The first one garbles text that is read correctly today.

**The verifier's correction. It wins over the first proposal below:**

Keep UTF-8 and only stop replacing. Import `ResponseDecodingError`:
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

**First proposal:**

Decode the escapes in the body's charset, strictly. Import `codecs` and `ResponseDecodingError`.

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

**Trade-offs and behavior changes:**

These differ from today (old and new compared on 18 inputs; the rest were equal):

| Body and charset | Today | With the fix |
|---|---|---|
| `a=%E9`, `latin-1` or `windows-1252` | `'\ufffd'` | `'é'` |
| `a=%80`, `cp1252` | `'\ufffd'` | `'€'` |
| `a=%E9` with no charset, `a=%FF` with `utf-8` | `'\ufffd'` | `ResponseDecodingError` |
| `a=%81` with `cp1252`, `a=%E9` with `shift_jis` | `'\ufffd'` | `ResponseDecodingError` |
| `a=%C3%A9`, `latin-1` | `'é'` | `'Ã©'` |
| UTF-16 body holding `%C3%A9`, `utf-16` | `'é'` | `'\ua9c3'` |

The fifth row is a real cost: a server that labels its body `ISO-8859-1` but escapes UTF-8 reads correctly today and would not after the fix. The WHATWG form parser always reads escapes as UTF-8. If that server is judged more likely than a Latin-1 one, keep `encoding="utf-8"` and add only `errors="strict"`. An error body with a bad escape would give `error_body` `None` where today it gives a mapping holding U+FFFD (`decode_error` catches it). No signature changes. With the fix alone: `tests` folder 1603 passed, 1 skipped (3.14) and 1601 passed, 3 skipped (3.12); ruff and mypy clean. Time per call, before and after: 3 plain pairs 4.3 to 4.5 µs (3.12) and 4.4 to 4.7 µs (3.14); 20 escaped pairs 78 to 81 µs and 84 to 82 µs. That is within a few per cent.

### Test

Fails today, passes with the fix:

    def test_an_escaped_byte_is_read_in_the_named_charset():
        assert FormCodec().decode(b"a=%E9", "latin-1") == {"a": "\u00e9"}
        assert FormCodec().decode(b"a=%C3%A9", "us-ascii") == {"a": "\u00e9"}
        with pytest.raises(ResponseDecodingError, match="utf-8"):
            FormCodec().decode(b"a=%E9")

The hunt named no test file. `endpoint/tests/test_formats.py` is where tests of this code are now.

### Verified

revised -- the silent U+FFFD is real; honouring the charset is not the smallest or safest fix, as the WHATWG form standard reads escapes as UTF-8 and the proposed fix turns a UTF-8 escape under a Latin-1 label, right today, into mojibake

## codecs.form_codec-03: `encode` lets `UnicodeEncodeError` out

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/codecs/form_codec.py:53`. `FormCodec.encode`, line 53
- Files: `endpoint/src/endpoint/codecs/form_codec.py`, `endpoint/tests/test_formats.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Settles the `FormCodec` half of codecs.base-E3 (now codecs.csv_codec-05), which is right. `Codec.encode` says it raises `RequestEncodingError` for a value the format cannot carry. A lone surrogate in a key or a value raises `UnicodeEncodeError` from `urlencode`, outside any `try`. Only direct use of the codec sees it. A call through a client is converted by `encode_body`.

### Evidence

On 3.12 and 3.14, `FormCodec().encode({"a": "\ud800"})` and `FormCodec().encode({"\ud800": 1})` raise `UnicodeEncodeError: 'utf-8' codec can't encode character '\ud800' in position 0: surrogates not allowed`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/form_codec.py:52-53`:

```python
            raise RequestEncodingError(str(exc)) from exc
        return urlencode(pairs).encode("ascii")
```

### Context

- **Callers:** `FormCodec` is used at `endpoint/src/endpoint/codecs/registry.py:28`. Found by searching for the name.
- **Same fault elsewhere:** also reported as codecs.base-E3, below.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_codecs.py`, `endpoint/tests/test_encoding.py`, `endpoint/tests/test_formats.py`.

**codecs.base-E3, seen from `codecs.base`: `CSVCodec.encode` and `FormCodec.encode` leak `UnicodeEncodeError`**

The protocol says `encode` raises `RequestEncodingError` for a value the format cannot carry. Both public codecs raise `UnicodeEncodeError` for a lone surrogate. CSV encodes to UTF-8 outside its `try` (line 59); form calls `urlencode` outside its `try`. Calls through a client are not affected, because `encode_body` converts it. Only direct use of the codec sees it.

Verdict: confirmed -- both halves reproduced

Run on 3.12 and 3.14:

    CSVCodec().encode([{"a": "\ud800"}])   # UnicodeEncodeError
    FormCodec().encode({"a": "\ud800"})    # UnicodeEncodeError

### Fix

Use the same message as `encode_body`, so a call through a client reads as it does now:

    try:
        return urlencode(pairs).encode("ascii")
    except UnicodeEncodeError as exc:
        raise RequestEncodingError(
            f"the body cannot be written as {exc.encoding}: {exc.reason}",
        ) from exc

**Trade-offs and behavior changes:**

A direct caller that catches `UnicodeEncodeError` or `ValueError` around `FormCodec.encode` would no longer catch it. Through a client the class and message are the same (run before and after). No other input tried changed. With the fix alone: `tests` folder 1603 passed, 1 skipped (3.14) and 1601 passed, 3 skipped (3.12); ruff and mypy clean.

### Test

Fails today, passes with the fix:

    with pytest.raises(RequestEncodingError, match="surrogates"):
        FormCodec().encode({"a": "\ud800"})

The hunt named no test file. `endpoint/tests/test_formats.py` is where tests of this code are now.

### Verified

confirmed -- reproduced; the fix alone passes

## codecs.form_codec-04: `encode` refuses a mapping and says it must be a mapping

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/codecs/form_codec.py:42`. `FormCodec.encode`, line 42
- Files: `endpoint/src/endpoint/codecs/form_codec.py`, `endpoint/tests/test_formats.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The check is `isinstance(value, dict)`. A `MappingProxyType`, `UserDict` or `ChainMap` is refused with "a form body must be a mapping, got mappingproxy". The same mapping one level down is accepted, because `flatten_pairs` tests `Mapping`. Only direct use of the codec meets this.

### Evidence

On 3.14:

    FormCodec().encode(MappingProxyType({"a": 1}))
    # RequestEncodingError: a form body must be a mapping, got mappingproxy
    FormCodec().encode({"m": MappingProxyType({"a": 1})})
    # b'm%5Ba%5D=1'

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/form_codec.py:41-43`:

```python
        """Return one mapping as form pairs, nesting written in brackets."""
        if not isinstance(value, dict):
            raise RequestEncodingError(
```

### Context

- **Callers:** `FormCodec` is used at `endpoint/src/endpoint/codecs/registry.py:28`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_codecs.py`, `endpoint/tests/test_encoding.py`, `endpoint/tests/test_formats.py`.

### Fix

Import `Mapping` from `collections.abc` at run time and test it:

    if not isinstance(value, Mapping):

**Trade-offs and behavior changes:**

Non-`dict` mappings are now written where they raised. Compared on `dict`, `list`, `str`, `None` and three other mapping types: nothing else changed. With the fix alone: `tests` folder 1603 passed, 1 skipped (3.14) and 1601 passed, 3 skipped (3.12); ruff and mypy clean.

### Test

`assert FormCodec().encode(MappingProxyType({"a": 1})) == b"a=1"`. Fails today, passes with the fix.

The hunt named no test file. `endpoint/tests/test_formats.py` is where tests of this code are now.

### Verified

confirmed -- reproduced; the fix alone passes

## Considered

- `encode` writes UTF-8 even when the request's `Content-Type` names another charset. `encode_body` says the named charset is used for a `text` type only, and the form standard is UTF-8.
- A repeated key keeps its last value. The docstring says so.
- `decode` accepts any text, so an HTML page labelled as a form becomes one odd key. Every string parses as a form, and `strict_parsing=True` would refuse bodies that work, such as `a&b=1`.
- An empty list or mapping sends nothing. `encode_collection` states the rule: no API reads an empty repeat as a value.
- `None` is sent as `name=`. `flatten_pairs` says form APIs read that as clearing a field, and `tests/test_declarations.py` pins it.
- The comprehension at lines 47-50 looks like a copy of `flatten_pairs`. It is needed: the top level has no parent name, so passing the whole mapping would write `[a]`.
- `decode` does not rebuild nesting from brackets. It is not said to, and `test_a_form_reads_back_to_its_bracketed_names` pins the flat names.
- `.encode("ascii")` is safe: `urlencode` escapes every non-ASCII byte.
- codecs.base-E3 (now codecs.csv_codec-05, codecs.form_codec-03) and codecs.base-E5 (now codecs.form_codec-02) are both right for this module. They are findings -03 and -02.

Every mutation tried is in `../original/modules/codecs.form_codec.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* A `charset` such as `punycode` or `utf-16` on a form response. No server is known to send one, so the UTF-16 row in -02 is not a finding of its own.
