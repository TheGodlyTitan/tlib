# Module: codecs.registry

- Stage: verified
- File: endpoint/src/endpoint/codecs/registry.py

## codecs.registry-01: No test in `tests` checks the order of the codec lookup

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/codecs/registry.py:44-48`. `find_codec`, lines 44-48
- Files: `endpoint/tests/test_codecs.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring promises that an exact match wins over a suffix. No test in `tests` checks it. A change that lets `+xml` win passes all of `tests`. A user who registers `application/atom+xml` with named lists would then get the plain `+xml` codec. No test anywhere checks that the last `+` marks the suffix.

### Evidence

Mutations 9 and 11 below survive the full `tests` folder (1603 passed, 1 skipped). In `examples`, one NWS test catches mutation 9 and none catches mutation 11. `examples/nws/client.py` line 140 is the real caller that relies on the order: `CODECS = {ATOM: XMLCodec(lists=("entry",))}`. Endpoint's own tests are meant to prove the package without the examples.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 9 | 44 | A registered suffix wins over an exact match | `tests`, `examples` | survived in `tests`; caught by `examples` (1 failed) | codecs.registry-01 |
| 11 | 47 | First `+` instead of last (`partition`) | `tests`, `examples` | survived | codecs.registry-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/codecs/registry.py:43-48`:

```python
        return None
    exact = codecs.get(media)
    if exact is not None or "+" not in media:
        return exact
    suffix = media.rpartition("+")[2]
    return codecs.get(f"+{suffix}")
```

### Context

- **Callers:** `find_codec` is used at `endpoint/src/endpoint/engine/bodies.py:58`, `endpoint/src/endpoint/engine/failures.py:67`, `endpoint/src/endpoint/engine/responses.py:145`. Found by searching for the name.
- **Related findings:** codecs.registry-02.

### Fix

Add to `tests/test_codecs.py` (the current code is right):
```python
from endpoint.codecs import (
    DEFAULT_CODECS,
    find_codec,
)


def test_a_media_type_is_looked_up_exactly_then_by_its_last_suffix():
    own, family = XMLCodec(lists=("entry",)), XMLCodec()
    codecs      = {"application/atom+xml": own, "+xml": family}
    assert find_codec(codecs, "application/atom+xml") is own
    assert find_codec(codecs, "application/a+b+xml")  is family
```
`DEFAULT_CODECS` in this import is only used by codecs.registry-02. Leave it out if this fix goes in alone.

**Trade-offs and behavior changes:**

None for users, as only a test is added. Checked: tried in a copy with the test of -02. Full `tests` gave 1606 passed, 1 skipped. ruff and mypy were clean.

### Test

The test above. It fails on mutation 9 and on mutation 11.

### Verified

confirmed -- mutations 9 and 11; mutation rerun: the full `tests` folder misses it, the proposed test catches it and passes on the unchanged source

## codecs.registry-02: Nothing in `tests` checks that `application/csv` has a codec

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/codecs/registry.py:26`. `DEFAULT_CODECS`, line 26
- Files: `endpoint/tests/test_codecs.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`docs/guides/models.md` line 35 lists `application/csv` beside `text/csv`. Removing the entry passes all of `tests`. A CSV reply with that label would then go to the model adapter.

### Evidence

Mutation 4 below survives the full `tests` folder (1603 passed, 1 skipped). Two tests in `examples` catch it.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 4 | 26 | Drop `application/csv` | `tests`, `examples` | survived in `tests`; caught by `examples` (2 failed) | codecs.registry-02 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/codecs/registry.py:25-27`:

```python
    "+xml":            XMLCodec(),
    "application/csv": CSVCodec(),
    "text/csv":        CSVCodec(),
```

### Context

- **Callers:** `DEFAULT_CODECS` is used at `endpoint/src/endpoint/clients/base.py:184`, `endpoint/src/endpoint/engine/runtime.py:132`. Found by searching for the name.
- **Related findings:** codecs.registry-01.

### Fix

Add to `tests/test_codecs.py`. It needs `DEFAULT_CODECS` and `find_codec` from `endpoint.codecs` (the import shown in codecs.registry-01):
```python
@pytest.mark.parametrize("media", ["text/csv", "application/csv"])
def test_both_csv_types_have_a_codec(media):
    assert isinstance(find_codec(DEFAULT_CODECS, media), CSVCodec)
```

**Trade-offs and behavior changes:**

None for users, as only a test is added. Checked: tried in a copy with the test of -01. Full `tests` gave 1606 passed, 1 skipped. ruff and mypy were clean.

### Test

The test above. It fails on mutation 4.

### Verified

confirmed -- mutation 4; mutation rerun: the full `tests` folder misses it, the proposed test catches it and passes on the unchanged source

## Considered

- An override of `application/xml` does not reach `text/xml` or `+xml`. Each key is its own entry, the guide says `CODECS` adds to the built-in ones, and `examples/fred/client.py` registers both XML types on purpose.
- Three `XMLCodec()` and two `CSVCodec()` instances, shared by all clients. The built-in codecs keep no state between calls. Using one instance per class would gain nothing.
- `DEFAULT_CODECS` is a plain dict, also handed out as the default of `Runtime.codecs`. Its type is `Mapping`, the client copies it before adding its own entries, and no code writes to it.
- The docstring says `None` means "use the adapter". That is true on the response path (`engine/responses.py`). The request and error paths treat `None` in their own way, which is their choice.
- No `+csv` or `+form` family. Only `+xml` and `+json` are in common use, and `+json` goes to the adapter by design.

Every mutation tried is in `../original/modules/codecs.registry.md`.

## Minor

- none

## Unproven

- none
