---
id: CONTRACT-0027
title: "The `doctype` docstring says entities are not expanded, but they are"
type: contract
severity: low
status: fixed
where: "src/endpoint/codecs/xml_builder.py:16"
symbol: "StrictTreeBuilder.doctype"
files:
  - "src/endpoint/codecs/xml_builder.py"
depends: []
after: []
known_as:
  - "HUNT-001/codecs.xml_builder-01"
question: "Is documenting the required Expat version enough against malicious XML? Recommended: Yes. Refusing at the DOCTYPE costs a second pass over each response."
answer: "recommended"
note: ""
commits:
  - "fc935dada5b9e03f55ccf8c7256e70108bdc075b"
duplicate_of: ""
---

## Problem

The docstring says it raises "before its entities are expanded". Raising from a `TreeBuilder` target does not stop Expat. Expat reads on through what it was fed, expands the entities, and only then does the error come out. A 381-byte body costs about 80 ms. The same body refused by `pyexpat` costs 0.02 ms. A maintainer would believe this class blocks expansion, when the block is Expat's own limit (2.4.1 and newer). The Python docs say a system Expat may be older: https://docs.python.org/3.12/library/xml.html#xml-security. No older Expat was tried here. No handler of ours receives the expanded text, and the caller still gets the right error, so this is low.

## Evidence

The time grows with the size of the expansion, although the document is always refused. A parser that stops would take the same time for each row.
```python
import time
from xml.parsers import expat
from xml.etree import ElementTree
from endpoint.codecs.xml_builder import StrictTreeBuilder

def laughs(n):
    d = '<!DOCTYPE r [<!ENTITY a0 "aaaaaaaaaa">' + "".join(
        f'<!ENTITY a{i} "' + f"&a{i-1};"*10 + '">' for i in range(1, n+1)) + ']>'
    return (d + "<r>&a%d;</r>" % n).encode()

def t(f):
    s = time.perf_counter()
    try: f(); r = "ok"
    except BaseException as e: r = type(e).__name__
    return f"{1000*(time.perf_counter()-s):8.2f} ms {r}"

def etree(doc):
    ElementTree.fromstring(doc, parser=ElementTree.XMLParser(target=StrictTreeBuilder()))

class Stop(Exception): pass
def pyexp(doc):
    p = expat.ParserCreate()
    def h(*a): raise Stop
    p.StartDoctypeDeclHandler = h
    p.Parse(doc, True)

for n in (1, 3, 4, 5, 6, 9):
    d = laughs(n)
    print(f"a{n} ({len(d)} B) etree {t(lambda: etree(d))} | pyexpat {t(lambda: pyexp(d))}")
```
Output on 3.12.10 (Expat 2.7.1). 3.14.3 (Expat 2.7.3) gives the same shape.
```
a1 (106 B) etree     0.09 ms ResponseDecodingError | pyexpat     0.02 ms Stop
a3 (216 B) etree     0.16 ms ResponseDecodingError | pyexpat     0.01 ms Stop
a4 (271 B) etree     1.44 ms ResponseDecodingError | pyexpat     0.01 ms Stop
a5 (326 B) etree    14.10 ms ResponseDecodingError | pyexpat     0.02 ms Stop
a6 (381 B) etree    86.57 ms ResponseDecodingError | pyexpat     0.02 ms Stop
a9 (546 B) etree    82.67 ms ResponseDecodingError | pyexpat     0.02 ms Stop
```
(a9 is no slower than a6 because Expat's amplification limit ends it.)

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 9 | 15-19 | Store the name and raise in `close()` | `tests` | survived | Callers see the same error for well-formed documents, and expansion already happens today (-01) |

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/codecs/xml_builder.py:15-17`:

```python
    def doctype(self, name: str, pubid: str | None, system: str | None) -> None:
        """Raise for any ``<!DOCTYPE``, before its entities are expanded."""
        raise ResponseDecodingError(
```

## Context

- **Callers:** `StrictTreeBuilder` is used at `endpoint/src/endpoint/codecs/xml_codec.py:47`. Found by searching for the name.

Legacy HUNT-001/codecs.xml_builder-01 · local/endpoint/hunts/001/findings.md:216 · local/endpoint/hunts/001/modules/codecs.xml_builder.md:6

`endpoint/src/endpoint/codecs/xml_builder.py:16`. `StrictTreeBuilder.doctype`, line 16

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/codecs.xml_builder.md:5, trace.md:123. Raised low, verdict revised, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits fc935da.

## Fix

**The verifier's correction. It wins over the first proposal below:**

"Expat's own limit" hides the version. Say:
```python
"""Raise for any ``<!DOCTYPE``.

Expat reads on through what it was given before the error comes out,
so declared entities are still expanded. Only Expat's own limit
(2.4.1 and newer) bounds that.
"""
```
With an older, unpatched system Expat, a body under 1 KB could expand without limit although it is refused. The Python docs (3.12, `xml`, footnote 1) say 2.4.1 and newer is not vulnerable and that system libraries may be older. Red Hat ships a fix for CVE-2013-0340 in its patched 2.2.10, so a version number alone does not show the gap. No unprotected Expat could be tried. It stays low: it needs such a build and a hostile server.

**First proposal:**

Correct the docstring.
```python
        """Raise for any ``<!DOCTYPE``.

        Expat reads on through what it was fed before the error comes out, so
        declared entities are still expanded, up to Expat's own limit.
        """
```
Tested alone in a copy: `tests` 1603 passed, 1 skipped; ruff and mypy pass.

**Trade-offs and behavior changes:**

No behaviour or public API change (docstring only). The wasted work stays. Stopping it is a different change, in `XMLCodec.decode`: for example a first pass with `pyexpat` that raises at the DOCTYPE and stops at the first element. It would add work to every XML response, so it is not proposed. That pass was not built or tested in the codec.

## Test

None needed for a docstring.

## Verified

revised -- the docstring is wrong (time grows with the expansion on 3.12 Expat 2.7.1 and 3.14 Expat 2.7.3); the correction must say what an older Expat does
