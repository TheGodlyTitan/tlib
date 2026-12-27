---
id: CONTRACT-0089
title: "`CODECS = {\"application/atom+xml\": None}` does not switch the XML codec off"
type: contract
severity: low
status: unverified
where: "src/endpoint/codecs/registry.py:33"
symbol: "find_codec"
files:
  - "src/endpoint/codecs/registry.py"
  - "tests/test_client.py"
depends: []
after: []
known_as:
  - "submission/fix-2026-12-26/codec-none-suffixed"
question: ""
answer: ""
note: "Found while fixing the open reports of 2026-12-26. Not caused by those fixes. TYPING-0003 documented None as switching a codec off."
commits: []
duplicate_of: ""
---

## Problem

A client sets `None` for one media type that ends in `+xml`.

- **Actual:** the `+xml` codec still reads it.
- **Expected:** the adapter reads it, as for `application/xml`. The clients guide says `None` switches a built-in codec off, and `find_codec` says an exact match wins over a suffix.
- **Who meets it:** a client whose adapter reads one XML format itself. `{"+xml": None}` works, but for every such format.

## Evidence

```python
from endpoint.codecs import DEFAULT_CODECS
from endpoint.codecs.registry import find_codec

for media in ("application/xml", "application/atom+xml"):
    print(media, find_codec({**DEFAULT_CODECS, media: None}, media))
```

```text
application/xml None
application/atom+xml <endpoint.codecs.xml_codec.XMLCodec object at 0x...>
```

The same on Python 3.14.3 and 3.12.10 with current dependencies, and on 3.12.10 with httpx2 2.0.0, pydantic 2.4.2 and msgspec 0.18.4. Run at 739e963.

## Cause

`find_codec` takes `codecs.get(media)`, which is `None` both for an entry of `None` and for no entry.

## Context

- **Must keep working:** a suffixed type with no entry uses the suffix's codec

## Fix

Return the entry where `media in codecs`.

- **Tried:** no

## Test

In `tests/test_client.py`, both modes: the entry above leaves the body to the adapter, and another `+xml` type is still read as XML.

## Verified
