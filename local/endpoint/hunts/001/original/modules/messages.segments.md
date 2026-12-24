# messages.segments
Verdict: minor changes
Verified: 2026-12-23, 4 confirmed, 0 revised, 0 rejected

## messages.segments-01: `same_segment` calls values alike that are written differently
- Verdict:   confirmed -- output rerun on 3.12 and 3.14; the fix alone passes the suite; a declared call with an `encoder=` behaves as before, because it compares encoded values
- Final severity: low
- Where:     `same_segment`, lines 67-68
- Type:      contract
- Severity:  low
- Problem:   The name and docstring say "written alike in a path". The shortcut answers `True` for any two equal values of one type. Equal values can be written differently: aware datetimes in two zones, `Decimal("1.0")` and `Decimal("1.00")`, `0.0` and `-0.0`. A call can then change the path text of a value that a mount fixed. It is low because no example fixes such a value.
- Evidence:  Script on the unchanged source, same output on 3.12 and 3.14:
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
- Fix:       Compare the text first. Use equality only for values that have no text (they rely on a marker's `encoder`).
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
- Trade-off: Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. No public API change (`same_segment` is not top-level). Differences found: the three pairs above now give `False`, so `bind`, `request`, a declared call and a nested mount now refuse them. Equal values with no text form still pass. Cost on `check_fixed` (it runs only when a call supplies a fixed value): same object 137 -> 105 ns; equal but separate strings 151 ns -> 2.4 us; `119` against `"119"` unchanged at 2.4 us.
- Test:
  ```python
  noon = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
  assert not same_segment(noon, noon.astimezone(timezone(timedelta(hours=1))))
  assert not same_segment(Decimal("1.0"), Decimal("1.00"))
  ```
  Fails on the unchanged source, passes with the fix.

## messages.segments-02: A refused value for a fixed parameter does not name the parameter
- Verdict:   confirmed -- messages rerun; the fix alone passes the suite, ruff and mypy
- Final severity: low
- Correction: It does not reach `bind`; components.base-03 does, and the two apply together.
- Where:     `check_fixed`, lines 72-78
- Type:      contract
- Severity:  low
- Problem:   If the supplied value has no path text (`None`, `""`, `".."`), the error comes from inside `same_segment`. It does not name the parameter and does not say it is fixed. For `None` it tells the caller to set `encoder=`, which does not help. A wrapper that forwards an optional `kind=None` meets this. Other path errors name the parameter (`render_named` in `template.py`).
- Evidence:  A mount `@namespace(path="/{kind}", kind="y")` on a resource with `def get(self, n: int, kind: str | None = None)`:
  ```
  api.items.get(1, kind=None)
    RequestValidationError a value of type NoneType has no text form; pass text, or set encoder= on its marker
  api.items.request("GET","/1",dict,path_params={"kind": None})
    RequestValidationError a value of type NoneType has no text form; pass text, or set encoder= on its marker
  api.items.request("GET","/1",dict,path_params={"kind": ""})
    RequestValidationError '' is not a path value: it is empty, '.' or '..', or has such a part between slashes
  ```
- Fix:       In `check_fixed`:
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
- Trade-off: Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. Only the message text of these errors changes; the class is the same. The `encoder=` advice stays in the chained text. `bind` calls `same_segment` directly, so it is not changed (see E1).
- Test:
  ```python
  with pytest.raises(RequestValidationError, match="'kind' is fixed"):
      check_fixed("kind", "hr", None)
  ```
  Fails on the unchanged source, passes with the fix.

## messages.segments-03: Only `:` of the literal path characters is tested
- Verdict:   confirmed -- mutations 2 and 3 pass the full `tests` folder and fail with the test
- Final severity: low
- Where:     `SEGMENT_SAFE`, line 17
- Type:      test
- Severity:  low
- Problem:   The docstring says encoding these characters corrupts identifiers. Removing `@`, or everything but `:` and `=`, passes the whole suite.
- Evidence:  Mutations 2 and 3 below.
- Fix:       Add to `tests/test_core.py`:
  ```python
  def test_every_pchar_delimiter_stays_literal():
      assert encode_segment("a:@!$&'()*+,;=b") == "a:@!$&'()*+,;=b"
  ```
- Trade-off: None. One test; it passes on the unchanged source and no source changes.
- Test:      The test above. It fails under mutations 2 and 3.

## messages.segments-04: Nothing tests what `same_segment` treats as alike
- Verdict:   confirmed -- mutations 12, 13 and 15 pass the full `tests` folder and fail with the test
- Final severity: low
- Where:     `same_segment`, lines 62-69
- Type:      test
- Severity:  low
- Problem:   The documented rule "an enum member and its value are" has no test. Comparing raw values passes the whole suite. So does dropping the type check (then fixed `1` accepts `True`, written `true`), and dropping the equality path that values with no text form need.
- Evidence:  Mutations 12, 13 and 15 below.
- Fix:       Add:
  ```python
  class Kind(Enum):
      HR = "hr"

  def test_values_are_alike_when_written_alike():
      assert same_segment(Kind.HR, "hr")
      assert same_segment(119, "119")
      assert not same_segment(1, True)
      assert same_segment((1, 2), (1, 2))
  ```
- Trade-off: None. One test; it passes on the unchanged source and with the fix of 01.
- Test:      The test above. It fails under mutations 12, 13 and 15.

## Elsewhere
### messages.segments-E1: `bind` gives an unnamed `RequestValidationError` for a refused value of a fixed parameter
- Verdict:   confirmed -- covered by components.base-03
- Final severity: low
- Owner: components.base-03
- Module:    components.base
- Severity:  low
- Problem:   `BaseComponent.bind` calls `same_segment` on a fixed name. `bind(kind=None)` or `bind(kind="")` raises `RequestValidationError` that does not name the parameter. The docstring says `bind` raises `DefinitionError` for a fixed parameter bound to another value.
- Evidence:  With the mount from 02:
  ```
  api.items.bind(kind=None)
    RequestValidationError a value of type NoneType has no text form; pass text, or set encoder= on its marker
  api.items.bind(kind="")
    RequestValidationError '' is not a path value: it is empty, '.' or '..', or has such a part between slashes
  ```

## Mutations
Unmutated copy: 1603 passed, 1 skipped. A copy that raises on import failed (exit 4). Every mutant below imported. Full `tests` folder, Python 3.14, stopping at the first failure.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 17 | `:` dropped from safe | tests | caught | |
| 2 | 17 | `@` dropped from safe | tests | survived | 03 |
| 3 | 17 | safe set cut to `:=` | tests | survived | 03 |
| 4 | 17 | `/` added to safe | tests | caught | |
| 5 | 17 | `?` added to safe | tests | caught | |
| 6 | 30 | empty part allowed | tests | caught | |
| 7 | 30 | `.` allowed | tests | caught | |
| 8 | 30 | `..` allowed | tests | caught | |
| 9 | 49 | value not split on `/` | tests | caught | |
| 10 | 56 | `UnicodeEncodeError` not wrapped | tests | caught | |
| 11 | 48 | `str(value)` instead of `query_scalar` | tests | caught | |
| 12 | 67 | equality shortcut removed | tests | survived | 04 |
| 13 | 67 | shortcut ignores type | tests | survived | 04 |
| 14 | 67 | shortcut checks type only | tests | caught | |
| 15 | 69 | raw values compared | tests | survived | 04 |
| 16 | 74 | `check_fixed` inverted | tests | caught | |
| 17 | 74 | `check_fixed` never raises | tests | caught | |
| 18 | 76 | message drops the name | tests | caught | |

## Considered and kept
- A value with an unsafe part between slashes (`a//b`, `/a`, `a/../b`) is refused although `/` would be encoded. This is a recorded decision: a server may decode it.
- `+`, `;` and the other sub-delimiters are left literal. RFC 3986 allows them in a `pchar`.
- The equality path in `same_segment` looks redundant, but values that only a marker's `encoder` can write need it. 01 keeps it for them.
- `check_fixed` compares raw supplied values, not encoder output, on the `request` path. That path takes raw `path_params`; a declared call passes encoded values.
- `SEGMENT_SAFE` is in `__all__` but no other module imports it. Harmless. `UNSAFE_PARTS` is internal.
- `docs/operations.md` line 248 lists "empty, `.` or `..`" and omits the between-slashes case. It is short, not false.

## Unproven
- `"..;"` is sent as it is. Servlet containers such as Tomcat strip `;...` path parameters and may then read `..`. A request to such a server would settle it.
- A backslash is sent as `%5C` (`..\..` becomes `..%5C..`). Some servers treat a decoded backslash as a separator. A request to such a server would settle it.
