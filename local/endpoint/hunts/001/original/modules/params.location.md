# params.location
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 0 revised, 0 rejected

## params.location-01: No test checks the values of `Location`
- Verdict:   confirmed -- mutations 2 to 5 and 12 pass the full `tests` folder and fail the proposed test
- Final severity: low
- Where:     `Location`, lines 13-16
- Type:      test
- Severity:  low
- Problem:   `Location` is a public `StrEnum`, so its values are part of what a caller sees. `spec.location == "query"` works, and the duplicate wire name error prints the value ("as the query parameter"). Any value can be renamed, or two values swapped, and the whole suite still passes. `tests/public_interface.txt` records the member names only.
- Evidence:  Mutations 2 to 5 and 12 below. Each ran the full `tests` folder on a mutated copy and passed (1603 passed, 1 skipped), the same result as the unmutated copy.
- Fix:       Add to `tests/test_binding.py`, and add `Location,` to its `from endpoint import (...)` block:
  ```python
  def test_a_location_reads_as_the_request_part_it_names():
      assert {each.name: each.value for each in Location} == {
          "PATH":   "path",
          "QUERY":  "query",
          "HEADER": "header",
          "BODY":   "body",
      }
  ```
- Trade-off: A deliberate change to a value must now also change this test. No source or public API change. Checked on a copy (Python 3.14): 1604 passed, 1 skipped; ruff on `tests` and `src` passed; mypy found no issues in 232 files.
- Test:      The test above. It fails for each of mutations 2 to 5 and 12.

## Elsewhere
### params.location-E1: A bare `Param()` marker raises an empty `NotImplementedError`
- Verdict:   confirmed -- reproduced; the same issue as params.base-01
- Final severity: low
- Owner: params.base-01
- Module:    params.base
- Severity:  low
- Problem:   `Param` is public and documented as "Base marker describing where one argument goes and under what name". An SDK author who writes `Annotated[str, Param()]`, for example to set only `alias`, gets a `NotImplementedError` with no message from `Param.location`. It is not an Endpoint error, and it names neither the operation nor the argument. The class is defined without complaint. The error appears at `check_operations` or at the first call.
- Evidence:  Script, same output on Python 3.12 and 3.14:
  ```python
  from typing import Annotated
  from endpoint import Client, Namespace, Param, namespace, operation
  from endpoint.testing import MockTransport, check_operations

  class N(Namespace):
      @operation.get("/a")
      def a(self, q: Annotated[str, Param()]) -> dict: ...

  class C(Client):
      HOST = "https://api.test"
      @namespace(path="/n")
      def n(self) -> N: ...

  c = C(transport=MockTransport([]))
  for label, fn in (("check_operations", lambda: check_operations(c)), ("call", lambda: c.n.a("x"))):
      try:
          print(label, "->", fn())
      except BaseException as e:
          print(label, "->", type(e).__name__, repr(e))
  ```
  ```
  check_operations -> NotImplementedError NotImplementedError()
  call -> NotImplementedError NotImplementedError()
  ```

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | - | None (unmutated copy) | full `tests` | passed: 1603 passed, 1 skipped | baseline |
| 2 | 13 | `PATH = "route"` | full `tests` | survived | params.location-01 |
| 3 | 14 | `QUERY = "params"` | full `tests` | survived | params.location-01 |
| 4 | 15 | `HEADER = "headers"` | full `tests` | survived | params.location-01 |
| 5 | 16 | `BODY = "content"` | full `tests` | survived | params.location-01 |
| 6 | 2 | `Location` built on `Enum`, not `StrEnum` | full `tests` | caught: 1 failed (`test_public_interface`) | - |
| 7 | 10 | `class Location(str, Enum)` | full `tests` | caught: 1 failed (`test_public_interface`) | - |
| 8 | 14 | `QUERY = "path"` (alias of `PATH`) | full `tests` | caught: 63 failed | - |
| 9 | 15 | `HEADER = "query"` (alias of `QUERY`) | full `tests` | caught: 84 failed | - |
| 10 | 16 | `BODY = "header"` (alias of `HEADER`) | full `tests` | caught: 36 failed | - |
| 11 | 16 | Extra member `COOKIE = "cookie"` | full `tests` | caught: 1 failed (`test_public_interface`) | - |
| 12 | 13-14 | `PATH` and `QUERY` values swapped | full `tests` | survived | params.location-01 |
| 13 | 6 | `"Location"` removed from `__all__` | full `tests` | survived | Does not matter. Every import names `Location` (`from .location import Location`). `__all__` here only affects `import *` from this submodule, and no source, test or example does that. The public `__all__` lists are in `params/__init__.py` and `endpoint/__init__.py`. |

## Considered and kept
- `from __future__ import annotations` (line 1) does nothing here, because the module has no annotations. It has no effect on behaviour and matches the header of the other modules. Not worth a change.
- `StrEnum` rather than a plain `Enum`: `check_wire_names` in `binding/resolve.py` puts `{spec.location}` straight into its error message, which needs the plain value. The public interface record also pins the base class.
- No `COOKIE` member: nothing places an argument in a cookie, and there is no marker for it.
- `Location` is also the name of an HTTP response header (used in `engine/hops.py`). The docstring and the members make the meaning here clear, and the name is public. No rename.
- No entry in `elsewhere.md` is about this module.

## Unproven
None.
