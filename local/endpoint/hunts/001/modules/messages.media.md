# Module: messages.media

- Stage: verified
- File: endpoint/src/endpoint/messages/media.py

## messages.media-01: Space before `;` in a media type is not tested

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/media.py:17`, `endpoint/src/endpoint/messages/media.py:25`. `bare_media`, line 17; `read_charset`, line 25
- Files: `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

HTTP allows space before a `;`, as in `text/plain ; charset="latin-1" ; a=1`. The code handles it, but no test does. Two `strip()` calls can be removed and the suite still passes. Without the first, the media type keeps a trailing space, so codecs and a declared `media_type` stop matching it. Without the second, the charset comes back as `latin-1" `.

### Evidence

Mutations 3 and 12 below: each passes the full `tests` folder (1603 passed, 1 skipped).

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 3 | 17 | drop `.strip()` | full `tests` | survived | messages.media-01 |
| 12 | 25 | drop `value.strip()` | full `tests` | survived | messages.media-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/media.py:16-18`:

```python
    """Return a media type in lowercase, without its parameters."""
    return label.split(";")[0].strip().lower()

```

`endpoint/src/endpoint/messages/media.py:24-26`:

```python
        if name.strip().lower() == "charset":
            return value.strip().strip('"') or None
    return None
```

### Context

- **Callers:** `bare_media` is used at `endpoint/src/endpoint/engine/bodies.py:52`, `endpoint/src/endpoint/messages/response.py:107`, `endpoint/src/endpoint/operations/results.py:71`; `read_charset` is used at `endpoint/src/endpoint/engine/bodies.py:65`. Found by searching for the name.

### Fix

Add to `tests/test_messages.py`. No source change.
```python
def test_space_before_a_parameter_is_not_part_of_the_value():
    kind     = 'text/plain ; charset="latin-1" ; a=1'
    response = Response(200, {"content-type": kind})
    assert (response.media_type, response.charset) == ("text/plain", "latin-1")
```

**Trade-offs and behavior changes:**

One more test. Checked in a copy: full `tests` passes unchanged (1604 passed, 1 skipped), ruff and mypy pass.

### Test

The test above. It fails under mutation 3 and under mutation 12, each run against the full `tests` folder.

### Verified

confirmed -- mutations 3 and 12 pass the full `tests` folder and fail the proposed test

## Considered

- **Splitting on every `;`.** A quoted parameter may hold one: `boundary="a;charset=x"` reads as charset `x`. That needs a contrived header. A full parameter parser is not worth it.
- **Single quotes stay in the charset.** `charset='utf-8'` gives `'utf-8'` with its quotes. Single quotes are not HTTP quoting, and Python's codec lookup still finds UTF-8.
- **A repeated `Content-Type` is not split.** `application/json, application/json` is returned whole. The header allows one value, so this is a server fault.
- **Own parser instead of `email.message.Message`.** The two functions are a few lines, have clear `None` results and are tested.
- **`JSON_MEDIA` lives here.** Params, requests, clients and components all use it as the default body type. `"application/json"` literals in `testing/manifest.py` and `testing/route.py` mean a response or fixture type, not that default.
- **Names.** `bare_media` and `read_charset` say what they return, and their callers read correctly.

Every mutation tried is in `../original/modules/messages.media.md`.

## Minor

- none

## Unproven

- none
