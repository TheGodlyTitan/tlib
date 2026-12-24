# Module: testing.manifest

- Stage: verified
- File: endpoint/src/endpoint/testing/manifest.py

## testing.manifest-01: A manifest with a blank content type serves the response with that blank type

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/testing/manifest.py:74`, `from_manifest`
- Files: `endpoint/src/endpoint/testing/manifest.py`, `endpoint/tests/test_testing.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A manifest entry has a `content_type` of spaces, or only `;charset=utf-8`.

- **Actual:** the response is served with it, and has no media type.
- **Expected:** the type its file name gives, as for `""`.
- **Who meets it:** nobody was found. The effect stays inside a test, where a body is then read with the wrong codec.

### Evidence

```python
import json, tempfile
from pathlib import Path
from endpoint import Client, Response
from endpoint.testing.manifest import from_manifest

folder = Path(tempfile.mkdtemp())
(folder / "book.json").write_text("1")
for media in ("", "   ", ";charset=utf-8"):
    response = {"fixture": "book.json", "content_type": media}
    entry    = {"method": "GET", "example_path": "/x", "response": response}
    (folder / "manifest.json").write_text(json.dumps({"operations": [entry]}))
    wire = from_manifest(folder / "manifest.json")
    got  = Client("https://h.test", transport=wire).request("GET", "/x", Response)
    print(repr(media), "->", got.headers, got.media_type)
```

```text
'' -> {'content-type': 'application/json'} application/json
'   ' -> {'content-type': '   '} None
';charset=utf-8' -> {'content-type': ';charset=utf-8'} None
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

The check asks only whether the text is not empty.

### Context

- **Callers:** `from_manifest`, one function for both modes (`is_async=`)
- **Same fault elsewhere:** no other reader of manifests
- **Must keep working:** a real type is used as written
- **Useful:** none

### Fix

Ask whether anything stands before the `;`.

```python
            if not (isinstance(media, str) and media.split(";")[0].strip()):
```

- **Tried:** yes, with every other fix proposed for the entries added after the first sweep in one scratch copy: the script shows the expected result, the full suite passes on 3.14 (3039 passed) and 3.12 (3031 passed), and ruff and mypy are clean
- **Behavior changes:** such a manifest gets the type of its file name
- **Trade-offs:** none
- **Rejected:** none

### Test

In `endpoint/tests/test_testing.py`: both values give the type of the file name.

### Verified

Ran the script on 3.12, 3.14 and the oldest dependencies: the output is as shown. The fix gives the file name's type for both values and the full suite passes with it. `docs/guides/testing.md` and the docstring promise the file name's type only "where there is none", and nothing documents a blank type as wanted. Corrected **Callers**: there is no `MockTransport.from_manifest`. `test_a_manifests_content_type_is_served` takes the two new rows.

## Checked

- Every problem looked at here became a finding or proved wrong.
