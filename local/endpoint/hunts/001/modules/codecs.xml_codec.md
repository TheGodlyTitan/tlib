# Module: codecs.xml_codec

- Stage: verified
- File: endpoint/src/endpoint/codecs/xml_codec.py

## codecs.xml_codec-01: A charset Python knows but Expat does not makes a valid XML body fail

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/codecs/xml_codec.py:46-49`. `XMLCodec.decode`, lines 46-49
- Files: `endpoint/src/endpoint/codecs/xml_codec.py`, `endpoint/tests/test_formats.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The `Content-Type` charset goes straight to Expat. Expat reads only its own spellings and single-byte charsets. `charset=utf8`, `utf_8` and `utf-8-sig` fail on the first non-ASCII character with "not well-formed (invalid token)". ASCII bodies pass, so it looks random. `utf16`, `utf-16-le`, `shift_jis`, `gbk`, `big5`, `euc-kr` fail with "multi-byte encodings are not supported", even for ASCII bodies. `Response.text()`, `CSVCodec` and `FormCodec` read the same bytes. Also, the parser is built outside the `try`, so a charset with a NUL or a lone surrogate leaks a raw `ValueError` or `UnicodeEncodeError` from a direct `decode` call. Rated low only because no example client or named API was found that sends one of these. With one, this is medium.

### Evidence

Same output on 3.12 and 3.14.
```python
from endpoint import XMLCodec
for cs in ["utf-8", "utf8", "utf-8-sig", "shift_jis", "utf-8\x00"]:
    body = "<a>日本</a>".encode(cs.strip("\x00"))
    try: print(repr(cs), XMLCodec().decode(body, cs))
    except Exception as e: print(repr(cs), type(e).__name__, e)
```
```
'utf-8' 日本
'utf8' ResponseDecodingError response body is not valid XML: not well-formed (invalid token): line 1, column 3
'utf-8-sig' ResponseDecodingError response body is not valid XML: not well-formed (invalid token): line 1, column 0
'shift_jis' ResponseDecodingError response body is not valid XML: multi-byte encodings are not supported
'utf-8\x00' ValueError embedded null character
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/xml_codec.py:45-50`:

```python
        """Return the root element's own value, without its tag."""
        parser = ElementTree.XMLParser(
            target   = StrictTreeBuilder(),
            encoding = charset,
        )
        try:
```

### Context

- **Callers:** `XMLCodec` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_codecs.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_declarations.py`.

### Fix

Keep Expat for the names it reads itself. Decode every other charset with `decode_text`, as the CSV and form codecs do, and parse the text. Build the parser inside the `try`.
```python
from endpoint.messages import decode_text

EXPAT_CHARSETS = frozenset({
    "utf-8", "utf-16", "utf-16be", "utf-16le", "iso-8859-1", "us-ascii",
})
"""The charset names the XML parser reads by itself."""

# in decode
        document: bytes | str = content
        try:
            if charset and charset.lower() not in EXPAT_CHARSETS:
                document, charset = decode_text(content, charset), None
            parser = ElementTree.XMLParser(
                target   = StrictTreeBuilder(),
                encoding = charset,
            )
            root = ElementTree.fromstring(document, parser=parser)
            return self.read_element(root)
        except (...):   # unchanged
```
Import from `endpoint.messages`, not `endpoint.messages.text`: `test_layers` rejects the latter. Tested alone in a copy: `tests` 1603 passed, 1 skipped (3.14), 1601 passed, 3 skipped (3.12); example tests 433 passed; ruff and mypy pass. DOCTYPE is still refused on the text path.

**Trade-offs and behavior changes:**

Compared old and new over 24 charset names, 6 body encodings and 4 declarations, on both Pythons. No input that returned a value before returns a different value or an error now. Differences: errors become values; raw `ValueError` and `UnicodeEncodeError` become `ResponseDecodingError`. A UTF-8 body wrongly labelled `shift_jis` or `gbk` now gives mojibake, as `Response.text()` would, instead of an error. For a bad byte under a non-Expat name, the message is now "response body is not valid <charset>". The text path holds one more copy of the body. Time on a 195 KB body with `utf-8` did not change (35-36 ms before and after). A multi-byte encoding named only in the XML declaration, with no header charset, still fails: that is an Expat limit and is not changed.

### Test

```python
@pytest.mark.parametrize("charset", ["utf8", "utf-8-sig", "shift_jis", "UTF16"])
def test_any_charset_python_knows_is_read(charset):
    content = "<a>日本</a>".encode(charset)
    assert XMLCodec().decode(content, charset) == "日本"
```
All four fail today and pass with the fix.

The hunt named no test file. `endpoint/tests/test_formats.py` is where tests of this code are now.

### Verified

confirmed -- every charset rerun on 3.12 and 3.14, raw `ValueError` included; the fix alone passes, and a DOCTYPE and a declared `Shift_JIS` still behave on the text path

## codecs.xml_codec-02: Two attributes with the same local name lose one value

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/codecs/xml_codec.py:62-64`. `XMLCodec.read_element`, lines 62-64
- Files: `endpoint/src/endpoint/codecs/xml_codec.py`, `endpoint/tests/test_formats.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Namespaces are dropped, and attributes go into a dict comprehension. So `id="1" x:id="2"` keeps only the last one, with no error. The class docstring says "A name that occurs twice becomes a list, whether it came from an attribute, a child or the element's own `text`." Children and `text` do that. Two attributes do not. Real vocabularies can pair such names (`lang` with `xml:lang`, `href` with `xlink:href`), but no example client meets it, so low.

### Evidence

```python
XMLCodec().decode(b'<a xmlns:x="urn:x" id="1" x:id="2"/>')        # {'id': '2'}
XMLCodec().decode(b'<p lang="en" xml:lang="fr">hi</p>')           # {'lang': 'fr', 'text': 'hi'}
XMLCodec().decode(b'<a xmlns:x="urn:x" id="1" x:id="2"><id>3</id></a>')  # {'id': ['2', '3']}
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/xml_codec.py:61-65`:

```python
        """Return one element as text or a mapping, children included."""
        value: dict[str, Any] = {
            local_name(name): item for name, item in element.attrib.items()
        }

```

### Context

- **Callers:** `XMLCodec` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_codecs.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_declarations.py`.

### Fix

Append only on a clash, so a lone attribute named in `lists` stays a scalar, as today.
```python
        value: dict[str, Any] = {}
        for name, item in element.attrib.items():
            key = local_name(name)
            if key in value:
                self.add(value, key, item)
            else:
                value[key] = item
```
Tested alone: `tests` 1603 passed, 1 skipped (3.12: 1601, 3 skipped); example tests 433 passed; ruff and mypy pass.

**Trade-offs and behavior changes:**

Compared 396 documents. The 99 that differ are exactly those with two attributes of one local name. There a string becomes a list. An XHTML-style `lang="en" xml:lang="en"` changes from `"en"` to `["en", "en"]`, so a model that declares `str` would now fail validation.

### Test

```python
def test_attributes_differing_only_by_namespace_are_both_kept():
    content = b'<a xmlns:x="urn:x" id="1" x:id="2"/>'
    assert XMLCodec().decode(content) == {"id": ["1", "2"]}
```

The hunt named no test file. `endpoint/tests/test_formats.py` is where tests of this code are now.

### Verified

confirmed -- reproduced; contradicts the class docstring ("a name that occurs twice becomes a list"); the fix alone passes

## codecs.xml_codec-03: Every element's full text is joined, then usually thrown away

- Severity: low
- Type: performance
- Where: `endpoint/src/endpoint/codecs/xml_codec.py:69-74`. `XMLCodec.read_element`, lines 69-74
- Files: `endpoint/src/endpoint/codecs/xml_codec.py`, `endpoint/tests/test_formats.py`
- Depends: codecs.xml_codec-05
- Status: open
- Question: none
- Note: none

### Problem

`"".join(element.itertext())` runs for every element, so each level re-reads everything below it. The result is used only for a leaf, or for an element with text of its own. For a feed, a list or a wrapper it is discarded. This runs on every XML response (the `nws` and `fred` clients).

### Evidence

Best of 20 runs, Python 3.14 (3.12 is alike), old and new:
```
body                                  old        new
nws alerts.atom fixture (2.9 KB)    0.150 ms   0.136 ms
same feed, 20x the entries (48 KB)  1.97 ms    1.89 ms
5000 attribute-only rows (175 KB)   18.8 ms    15.9 ms
1000 chains nested 5 deep (67 KB)   16.7 ms    13.9 ms
one chain 300 deep (2.7 KB)         2.99 ms    0.69 ms
```
```python
c = XMLCodec(lists=("entry",))
min(timeit.repeat(lambda: c.decode(body), number=5, repeat=20)) / 5
nest = lambda d: b"<a>\n"*d + b"<v>some text value</v>" + b"\n</a>"*d
```
The gain on the real feed is small (4-9%). It is kept because the fix only moves one line.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/xml_codec.py:68-75`:

```python

        text = "".join(element.itertext()).strip()
        if not value:
            return text
        own = (element.text, *(child.tail for child in element))
        if any(part and not part.isspace() for part in own):
            self.add(value, "text", text)
        return value
```

### Context

- **Callers:** `XMLCodec` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_codecs.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_declarations.py`.

### Fix

```python
        if not value:
            return "".join(element.itertext()).strip()
        own = (element.text, *(child.tail for child in element))
        if any(part and not part.isspace() for part in own):
            text = "".join(element.itertext()).strip()
            self.add(value, "text", text)
        return value
```
Tested alone: `tests` 1603 passed, 1 skipped (3.12: 1601, 3 skipped); example tests 433 passed; ruff and mypy pass. It touches other lines than -02.

**Trade-offs and behavior changes:**

None. 396 documents (attributes, mixed text, comments, CDATA, nesting, three `lists` settings) gave identical output.

### Test

No behaviour changes. `test_all_of_an_elements_text_is_kept` covers it.

The hunt named no test file. `endpoint/tests/test_formats.py` is where tests of this code are now.

### Verified

confirmed -- measured again: a chain 300 deep drops from 4.1 to 1.2 ms, flat bodies by 19-25%; the fix alone passes and the existing test covers the behaviour

## codecs.xml_codec-04: `lists="entry"` is accepted and does nothing

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/codecs/xml_codec.py:41-42`. `XMLCodec.__init__`, lines 41-42
- Files: `endpoint/src/endpoint/codecs/xml_codec.py`, `endpoint/tests/test_formats.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

A string is an `Iterable[str]`, so it type-checks and becomes a set of letters. `("entry")` without the comma is an easy slip. No error appears. A single entry then comes back as a mapping, not a list, and the caller's loop walks its keys.

### Evidence

```python
c = XMLCodec(lists=("entry"))
c.lists                                  # frozenset({'e', 'n', 't', 'r', 'y'})
c.decode(b"<r><entry>1</entry></r>")     # {'entry': '1'}
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/xml_codec.py:40-43`:

```python

    def __init__(self, lists: Iterable[str] = ()) -> None:
        self.lists = frozenset(lists)

```

### Context

- **Callers:** `XMLCodec` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_codecs.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_declarations.py`.

### Fix

```python
from endpoint.errors import ConfigurationError

        if isinstance(lists, str):
            raise ConfigurationError(
                f"lists takes several names; write ({lists!r},)",
            )
```
Tested alone: `tests` 1603 passed, 1 skipped (3.12: 1601, 3 skipped); example tests 433 passed; ruff and mypy pass.

**Trade-offs and behavior changes:**

`XMLCodec(lists="a")` works today by accident for a one-letter name, and would now raise. Longer strings never worked, unless a child was one letter of the string. The signature does not change.

### Test

```python
def test_one_name_as_a_string_is_refused():
    with pytest.raises(ConfigurationError, match="entry"):
        XMLCodec(lists="entry")
```

The hunt named no test file. `endpoint/tests/test_formats.py` is where tests of this code are now.

### Verified

confirmed -- reproduced; the fix alone passes

## codecs.xml_codec-05: No test checks attribute namespaces, stripping, or the `ValueError` path

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/codecs/xml_codec.py:54`, `endpoint/src/endpoint/codecs/xml_codec.py:63`, `endpoint/src/endpoint/codecs/xml_codec.py:69`. lines 54, 63, 69; `tests/test_formats.py`
- Files: `endpoint/tests/test_formats.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Three behaviours can break with the suite still green. The docstring promises namespaces are dropped from attributes, but only child namespaces are tested. Stripping of the whitespace round a value is untested. `ValueError` in the `except` turns an unsupported declared encoding into `ResponseDecodingError`, and nothing reaches it.

### Evidence

Mutations 6, 8 and 11 below survive the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 6 | 54 | `ValueError` not caught | `tests` | survived | codecs.xml_codec-05 |
| 8 | 63 | Attribute namespace kept | `tests` | survived | codecs.xml_codec-05 |
| 11 | 69 | Text not stripped | `tests` | survived | codecs.xml_codec-05 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/codecs/xml_codec.py:53-55`:

```python
        except (
            ElementTree.ParseError, LookupError, ValueError, RecursionError,
        ) as exc:
```

`endpoint/src/endpoint/codecs/xml_codec.py:62-64`:

```python
        value: dict[str, Any] = {
            local_name(name): item for name, item in element.attrib.items()
        }
```

`endpoint/src/endpoint/codecs/xml_codec.py:68-70`:

```python

        text = "".join(element.itertext()).strip()
        if not value:
```

### Context

- **Callers:** not searched: the finding names no single function or class.

### Fix

```python
def test_namespaces_are_dropped_from_attributes():
    content = b'<a xmlns:x="urn:x" x:id="2"/>'
    assert XMLCodec().decode(content) == {"id": "2"}


def test_surrounding_whitespace_is_stripped():
    assert XMLCodec().decode(b"<r><a>\n  1\n</a></r>") == {"a": "1"}


def test_a_declared_multi_byte_charset_is_a_decoding_error():
    content = b'<?xml version="1.0" encoding="Shift_JIS"?><a/>'
    with pytest.raises(ResponseDecodingError):
        XMLCodec().decode(content)
```
All pass on the unchanged module, and each fails under its mutation.

**Trade-offs and behavior changes:**

None. Tests only; checked by the runs above.

### Test

The fix is the test.

### Verified

confirmed -- mutations 6, 8 and 11; mutation rerun: the full `tests` folder misses it, the proposed test catches it and passes on the unchanged source

## Considered

- Should `XMLCodec.decode` stop entity expansion before the DOCTYPE error (left open by codecs.xml_builder-01)? No. A `pyexpat` first pass that stops at the DOCTYPE or the root element would work and costs a fixed 11-15 µs per response (10.8 µs on a 15-byte body whose decode takes 17.7 µs; 14.5 µs on a 50 KB one taking 16.8 ms). But the cost it would save is bounded by Expat's amplification limit. Measured here (Expat 2.7.3): the worst 381-byte nested body takes 85 ms; a 1 MB body with one large entity used many times takes 31 ms. A hostile server can spend as much CPU with a large honest body. It would also be a second parser to keep in step with the charset handling. It would matter only with a system Expat older than 2.4.1, which was not tested. Correct the docstring, as xml_builder-01 says.
- Text is stripped with `str.strip`, so a value of only a no-break space becomes `""`. Stripping is needed for indented documents, and nothing known depends on it.
- A collection with no items has no key, even if named in `lists`. The codec cannot know which element would have held it. The `fred` model gives its list a default.
- `lists` does not apply to attributes or the root. The docstring says "child names".
- `encode` always raises. Known limitation: XML cannot be written.
- `ValueError` and `RecursionError` are also caught around `read_element`, so a subclass's `ValueError` there is reported as bad XML. The only subclass, `FREDCodec`, changes `decode` after that call.
- The header charset wins over the XML declaration. That is the usual rule for HTTP.
- `add` and `read_element` are public. They are recorded in `tests/public_interface.txt` as subclass hooks.

Every mutation tried is in `../original/modules/codecs.xml_codec.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* How often real APIs send `charset=utf8` or a multi-byte charset with XML. A recorded header from a named API would raise -01 to medium.
