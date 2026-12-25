---
id: PERFORMANCE-0005
title: "Every element's full text is joined, then usually thrown away"
type: performance
severity: low
status: fixed
where: "src/endpoint/codecs/xml_codec.py:69-74"
symbol: "XMLCodec.read_element"
files:
  - "src/endpoint/codecs/xml_codec.py"
  - "tests/test_formats.py"
depends:
  - "TEST-0038"
after: []
known_as:
  - "HUNT-001/codecs.xml_codec-03"
question: ""
answer: ""
note: ""
commits:
  - "fb2a79b2c54683cbcfa9c8603ff6324db29c6681"
duplicate_of: ""
---

## Problem

`"".join(element.itertext())` runs for every element, so each level re-reads everything below it. The result is used only for a leaf, or for an element with text of its own. For a feed, a list or a wrapper it is discarded. This runs on every XML response (the `nws` and `fred` clients).

## Evidence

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

## Cause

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

## Context

- **Callers:** `XMLCodec` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_codecs.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_declarations.py`.

Legacy HUNT-001/codecs.xml_codec-03 · local/endpoint/hunts/001/findings.md:220 · local/endpoint/hunts/001/modules/codecs.xml_codec.md:179

`endpoint/src/endpoint/codecs/xml_codec.py:69-74`. `XMLCodec.read_element`, lines 69-74

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/codecs.xml_codec.md:92, trace.md:127. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits fb2a79b.

## Fix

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

## Test

No behaviour changes. `test_all_of_an_elements_text_is_kept` covers it.

The hunt named no test file. `endpoint/tests/test_formats.py` is where tests of this code are now.

## Verified

confirmed -- measured again: a chain 300 deep drops from 4.1 to 1.2 ms, flat bodies by 19-25%; the fix alone passes and the existing test covers the behaviour
