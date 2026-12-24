# Module: messages.segments

- Stage: verified
- File: endpoint/src/endpoint/messages/segments.py

## messages.segments-01: `same_segment` calls values alike that are written differently

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/segments.py:67-68`. `same_segment`, lines 67-68
- Files: `endpoint/src/endpoint/messages/segments.py`, `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The name and docstring say "written alike in a path". The shortcut answers `True` for any two equal values of one type. Equal values can be written differently: aware datetimes in two zones, `Decimal("1.0")` and `Decimal("1.00")`, `0.0` and `-0.0`. A call can then change the path text of a value that a mount fixed. It is low because no example fixes such a value.

### Evidence

Script on the unchanged source, same output on 3.12 and 3.14:
```python
a = datetime(2026,1,1,12,tzinfo=timezone.utc); b = a.astimezone(timezone(timedelta(hours=1)))
# for (a,b), (Decimal("1.0"),Decimal("1.00")), (0.0,-0.0):
print(same_segment(x, y), encode_segment(x), encode_segment(y))

class Snap(Resource[dict]):
    @operation.get("/{n}")
    def get(self, n: int, when: datetime | None = None) -> dict: ...
class Api(Client):
    HOST = "https://api.test"
    @namespace(path="/at/{when}", when=a)
    def snap(self) -> Snap: ...
t = MockTransport(); api = Api(transport=t)
# each call below is wrapped in try; the mock has no route, so it raises after recording
api.snap.get(1); api.snap.get(1, when=b); api.snap.request("GET", "/1", dict, path_params={"when": b})
print([c.url for c in t.calls])
```
```
True 2026-01-01T12:00:00+00:00 2026-01-01T13:00:00+01:00
True 1.0 1.00
True 0.0 -0.0
['https://api.test/at/2026-01-01T12:00:00+00:00/1', 'https://api.test/at/2026-01-01T13:00:00+01:00/1', 'https://api.test/at/2026-01-01T13:00:00+01:00/1']
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/segments.py:66-69`:

```python
    """
    if type(first) is type(second) and first == second:
        return True
    return encode_segment(first) == encode_segment(second)
```

### Context

- **Callers:** `same_segment` is used at `endpoint/src/endpoint/components/base.py:140`, `endpoint/src/endpoint/messages/segments.py:74`, `endpoint/src/endpoint/mounts/mount.py:195`. Found by searching for the name.

### Fix

Compare the text first. Use equality only for values that have no text (they rely on a marker's `encoder`).
```python
if first is second:
    return True
try:
    return encode_segment(first) == encode_segment(second)
except RequestValidationError:
    if type(first) is type(second) and first == second:
        return True
    raise
```

**Trade-offs and behavior changes:**

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. No public API change (`same_segment` is not top-level). Differences found: the three pairs above now give `False`, so `bind`, `request`, a declared call and a nested mount now refuse them. Equal values with no text form still pass. Cost on `check_fixed` (it runs only when a call supplies a fixed value): same object 137 -> 105 ns; equal but separate strings 151 ns -> 2.4 us; `119` against `"119"` unchanged at 2.4 us.

### Test

```python
noon = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
assert not same_segment(noon, noon.astimezone(timezone(timedelta(hours=1))))
assert not same_segment(Decimal("1.0"), Decimal("1.00"))
```
Fails on the unchanged source, passes with the fix.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

confirmed -- output rerun on 3.12 and 3.14; the fix alone passes the suite; a declared call with an `encoder=` behaves as before, because it compares encoded values

## messages.segments-02: A refused value for a fixed parameter does not name the parameter

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/segments.py:72-78`. `check_fixed`, lines 72-78
- Files: `endpoint/src/endpoint/messages/segments.py`, `endpoint/tests/test_security.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

If the supplied value has no path text (`None`, `""`, `".."`), the error comes from inside `same_segment`. It does not name the parameter and does not say it is fixed. For `None` it tells the caller to set `encoder=`, which does not help. A wrapper that forwards an optional `kind=None` meets this. Other path errors name the parameter (`render_named` in `template.py`).

### Evidence

A mount `@namespace(path="/{kind}", kind="y")` on a resource with `def get(self, n: int, kind: str | None = None)`:
```
api.items.get(1, kind=None)
  RequestValidationError a value of type NoneType has no text form; pass text, or set encoder= on its marker
api.items.request("GET","/1",dict,path_params={"kind": None})
  RequestValidationError a value of type NoneType has no text form; pass text, or set encoder= on its marker
api.items.request("GET","/1",dict,path_params={"kind": ""})
  RequestValidationError '' is not a path value: it is empty, '.' or '..', or has such a part between slashes
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/segments.py:71-78`:

```python

def check_fixed(name: str, declared: object, supplied: object) -> None:
    """Raise if a call contradicts a value its mount fixed."""
    if not same_segment(declared, supplied):
        raise RequestValidationError(
            f"path parameter {name!r} is fixed to {declared!r} by the mount "
            f"and cannot be {supplied!r}",
        )
```

### Context

- **Callers:** `check_fixed` is used at `endpoint/src/endpoint/components/base.py:208`, `endpoint/src/endpoint/operations/arguments.py:77`. Found by searching for the name.
- **Related findings:** components.base-03.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_security.py`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

It does not reach `bind`; components.base-03 does, and the two apply together.

**First proposal:**

In `check_fixed`:
```python
try:
    same = same_segment(declared, supplied)
except RequestValidationError as exc:
    raise RequestValidationError(
        f"path parameter {name!r} is fixed to {declared!r} by the mount: "
        f"{exc}",
    ) from exc
if not same:
    raise RequestValidationError(...)  # unchanged
```

**Trade-offs and behavior changes:**

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. Only the message text of these errors changes; the class is the same. The `encoder=` advice stays in the chained text. `bind` calls `same_segment` directly, so it is not changed (see E1).

### Test

```python
with pytest.raises(RequestValidationError, match="'kind' is fixed"):
    check_fixed("kind", "hr", None)
```
Fails on the unchanged source, passes with the fix.

The hunt named no test file. `endpoint/tests/test_security.py` is where tests of this code are now.

### Verified

confirmed -- messages rerun; the fix alone passes the suite, ruff and mypy

## messages.segments-03: Only `:` of the literal path characters is tested

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/segments.py:17`. `SEGMENT_SAFE`, line 17
- Files: `endpoint/tests/test_core.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring says encoding these characters corrupts identifiers. Removing `@`, or everything but `:` and `=`, passes the whole suite.

### Evidence

Mutations 2 and 3 below.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 2 | 17 | `@` dropped from safe | tests | survived | 03 |
| 3 | 17 | safe set cut to `:=` | tests | survived | 03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/segments.py:16-18`:

```python

SEGMENT_SAFE = ":@!$&'()*+,;="
"""Characters left literal inside a path segment.
```

### Context

- **Callers:** `SEGMENT_SAFE` is used at `endpoint/src/endpoint/messages/segments.py:55`. Found by searching for the name.

### Fix

Add to `tests/test_core.py`:
```python
def test_every_pchar_delimiter_stays_literal():
    assert encode_segment("a:@!$&'()*+,;=b") == "a:@!$&'()*+,;=b"
```

**Trade-offs and behavior changes:**

None. One test; it passes on the unchanged source and no source changes.

### Test

The test above. It fails under mutations 2 and 3.

### Verified

confirmed -- mutations 2 and 3 pass the full `tests` folder and fail with the test

## messages.segments-04: Nothing tests what `same_segment` treats as alike

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/segments.py:62-69`. `same_segment`, lines 62-69
- Files: `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The documented rule "an enum member and its value are" has no test. Comparing raw values passes the whole suite. So does dropping the type check (then fixed `1` accepts `True`, written `true`), and dropping the equality path that values with no text form need.

### Evidence

Mutations 12, 13 and 15 below.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 12 | 67 | equality shortcut removed | tests | survived | 04 |
| 13 | 67 | shortcut ignores type | tests | survived | 04 |
| 15 | 69 | raw values compared | tests | survived | 04 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/segments.py:61-70`:

```python

def same_segment(first: object, second: object) -> bool:
    """Return whether two values are written alike in a path.

    An enum member and its value are.
    """
    if type(first) is type(second) and first == second:
        return True
    return encode_segment(first) == encode_segment(second)

```

### Context

- **Callers:** `same_segment` is used at `endpoint/src/endpoint/components/base.py:140`, `endpoint/src/endpoint/messages/segments.py:74`, `endpoint/src/endpoint/mounts/mount.py:195`. Found by searching for the name.

### Fix

Add:
```python
class Kind(Enum):
    HR = "hr"

def test_values_are_alike_when_written_alike():
    assert same_segment(Kind.HR, "hr")
    assert same_segment(119, "119")
    assert not same_segment(1, True)
    assert same_segment((1, 2), (1, 2))
```

**Trade-offs and behavior changes:**

None. One test; it passes on the unchanged source and with the fix of 01.

### Test

The test above. It fails under mutations 12, 13 and 15.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

confirmed -- mutations 12, 13 and 15 pass the full `tests` folder and fail with the test

## Considered

- A value with an unsafe part between slashes (`a//b`, `/a`, `a/../b`) is refused although `/` would be encoded. This is a recorded decision: a server may decode it.
- `+`, `;` and the other sub-delimiters are left literal. RFC 3986 allows them in a `pchar`.
- The equality path in `same_segment` looks redundant, but values that only a marker's `encoder` can write need it. 01 keeps it for them.
- `check_fixed` compares raw supplied values, not encoder output, on the `request` path. That path takes raw `path_params`; a declared call passes encoded values.
- `SEGMENT_SAFE` is in `__all__` but no other module imports it. Harmless. `UNSAFE_PARTS` is internal.
- `docs/operations.md` line 248 lists "empty, `.` or `..`" and omits the between-slashes case. It is short, not false.

Every mutation tried is in `../original/modules/messages.segments.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* `"..;"` is sent as it is. Servlet containers such as Tomcat strip `;...` path parameters and may then read `..`. A request to such a server would settle it.
* A backslash is sent as `%5C` (`..\..` becomes `..%5C..`). Some servers treat a decoded backslash as a separator. A request to such a server would settle it.
