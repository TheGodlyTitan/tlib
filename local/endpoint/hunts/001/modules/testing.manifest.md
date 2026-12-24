# Module: testing.manifest

- Stage: verified
- File: endpoint/src/endpoint/testing/manifest.py

## testing.manifest-01: A manifest's declared content type is ignored

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/testing/manifest.py:65-70`, `endpoint/src/endpoint/testing/manifest.py:85-95`. `from_manifest`, lines 65-70; `media_type_of`, lines 85-95
- Files: `endpoint/src/endpoint/testing/manifest.py`, `endpoint/tests/test_testing.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The content type is guessed from the fixture's suffix, though the manifest records it under `response.content_type` (every entry with a fixture in `examples/minecraft/mock_data/manifest.json` does). Only `.json`, `.zip` and `.png` are known. A CSV, XML or `problem+json` answer is served as something else, so the client picks another codec than in production. The one shipped manifest agrees with the guess, so no current test is affected.

### Evidence

Manifest with `{"content_type": "text/csv", "fixture": "r.csv"}` and a 400 declaring `application/problem+json` in `e.json`.
```
/r application/octet-stream
/e application/json
api.request("GET", "/r", list) -> ResponseDecodingError: response body is not valid JSON
with the fix: text/csv, application/problem+json, [{'a': '1', 'b': '2'}]
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/testing/manifest.py:64-71`:

```python

        if fixture is None:
            content = b""
            headers: dict[str, str] = {}
        else:
            content = (root / fixture).read_bytes()
            headers = {"content-type": media_type_of(fixture)}

```

`endpoint/src/endpoint/testing/manifest.py:84-95`:

```python

def media_type_of(fixture: str) -> str:
    """Return the media type one fixture filename implies."""
    suffixes = {
        ".json": "application/json",
        ".zip":  "application/zip",
        ".png":  "image/png",
    }
    for suffix, media in suffixes.items():
        if fixture.endswith(suffix):
            return media
    return "application/octet-stream"
```

### Context

- **Callers:** `from_manifest` is not used elsewhere in the package by name; `media_type_of` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_testing.py`.

### Fix

Prefer the declared type.

```python
declared_type = response.get("content_type")
headers = {
    "content-type": declared_type or media_type_of(fixture),
}
```

**Trade-offs and behavior changes:**

A manifest whose declared type disagrees with its fixture's suffix is now served as declared. Without `content_type` nothing changes. The docstring could say the field is read. Full `tests` and `examples`, ruff and mypy pass.

### Test

Fails today, passes with the fix.

```python
def test_a_manifests_content_type_is_served(tmp_path):
    (tmp_path / "r.csv").write_bytes(b"a\r\n1\r\n")
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"operations": [
        {"method": "GET", "example_path": "/r",
         "response": {"content_type": "text/csv", "fixture": "r.csv"}},
    ]}), encoding="utf-8")
    response = from_manifest(path).send(Request("GET", "https://h.test/r"))
    assert response.media_type == "text/csv"
```

The hunt named no test file. `endpoint/tests/test_testing.py` is where tests of this code are now.

### Verified

confirmed -- rerun on 3.12 and 3.14: text/csv is served as octet-stream and problem+json as json; the fix serves the declared types

## Considered

- The return type is `MockRouter`, which has no `send`. A client takes `transport: Any`, so passing it type-checks, and `calls`, `last` and `paths` are all on `MockRouter`.
- Two entries with one method and example path leave the last. Routes match method and path only; the shipped manifest has no such pair.
- A bad entry raises a raw `KeyError` or `OSError`. It fails loudly in the test that loads it.

Every mutation tried is in `../original/modules/testing.manifest.md`.

## Minor

- none

## Unproven

- none
