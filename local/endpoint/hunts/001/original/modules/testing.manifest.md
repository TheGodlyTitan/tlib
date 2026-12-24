# testing.manifest
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## testing.manifest-01: A manifest's declared content type is ignored
- Verdict:   confirmed -- rerun on 3.12 and 3.14: text/csv is served as octet-stream and problem+json as json; the fix serves the declared types
- Final severity: low
- Where:     `from_manifest`, lines 65-70; `media_type_of`, lines 85-95
- Type:      bug
- Severity:  low
- Problem:   The content type is guessed from the fixture's suffix, though the manifest records it under `response.content_type` (every entry with a fixture in `examples/minecraft/mock_data/manifest.json` does). Only `.json`, `.zip` and `.png` are known. A CSV, XML or `problem+json` answer is served as something else, so the client picks another codec than in production. The one shipped manifest agrees with the guess, so no current test is affected.
- Evidence:  Manifest with `{"content_type": "text/csv", "fixture": "r.csv"}` and a 400 declaring `application/problem+json` in `e.json`.
```
/r application/octet-stream
/e application/json
api.request("GET", "/r", list) -> ResponseDecodingError: response body is not valid JSON
with the fix: text/csv, application/problem+json, [{'a': '1', 'b': '2'}]
```
- Fix:       Prefer the declared type.

```python
declared_type = response.get("content_type")
headers = {
    "content-type": declared_type or media_type_of(fixture),
}
```
- Trade-off: A manifest whose declared type disagrees with its fixture's suffix is now served as declared. Without `content_type` nothing changes. The docstring could say the field is read. Full `tests` and `examples`, ruff and mypy pass.
- Test:      Fails today, passes with the fix.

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

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 50 | `root = fixture_root if fixture_root is not None else manifest.parent` to `root = manifest.parent` | related | caught |  |
| 2 | 54 | `data.get("operations", [])` to `data.get("operations", [])[1:]` | related | caught |  |
| 3 | 58 | `path = f"{base_path}{example}"` to `path = example` | related | caught |  |
| 4 | 62 | `entry.get("status", response.get("status", 200))` to `response.get("status", entry.get("status", 200))` | related | caught |  |
| 5 | 70 | `headers = {"content-type": media_type_of(fixture)}` to `headers = {}` | related | caught |  |
| 6 | 80 | `if is_async:` to `if False:` | related | caught |  |
| 7 | 89 | `".zip": "application/zip",` to (removed) | related | caught |  |
| 8 | 95 | `return "application/octet-stream"` to `return "text/plain"` | related | caught |  |
| 9 | 51 | `manifest.read_text(encoding="utf-8")` to `manifest.read_text()` | related, then full `tests` | survived | Only a non-ASCII manifest on a non-UTF-8 locale. The explicit argument is plainly right. |

The unmutated copy passed. `related` is test_testing, test_inventory, test_execution, test_client, test_declarations and examples/minecraft/tests.

## Considered and kept
- The return type is `MockRouter`, which has no `send`. A client takes `transport: Any`, so passing it type-checks, and `calls`, `last` and `paths` are all on `MockRouter`.
- Two entries with one method and example path leave the last. Routes match method and path only; the shipped manifest has no such pair.
- A bad entry raises a raw `KeyError` or `OSError`. It fails loudly in the test that loads it.

## Unproven
None.
