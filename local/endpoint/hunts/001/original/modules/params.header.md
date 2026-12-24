# params.header
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 0 revised, 0 rejected

## params.header-01: No test checks every underscore is replaced, or that an alias is kept as written
- Verdict:   confirmed -- mutations M4 and M5 pass the full `tests` folder and fail the proposed test
- Final severity: low
- Where:     `Header.wire_name`, `src/endpoint/params/header.py` lines 21-23
- Type:      test
- Severity:  low
- Problem:   Two ordinary breakages pass the whole suite. A name with two underscores could send `x-api_key`. An alias such as `X_Tag` could be rewritten to `X-Tag`. Either would send the wrong header to SDK users. The code is correct today.
- Evidence:  Mutations M4 and M5 below, run against the full `tests` folder on a copy of the snapshot (Python 3.14). The unmutated copy gave `1603 passed, 1 skipped`.
  ```
  M4  return (self.alias or python_name).replace("_", "-")        rc 0  1603 passed, 1 skipped
  M5  return self.alias or python_name.replace("_", "-", 1)       rc 0  1603 passed, 1 skipped
  ```
  The only test of the rule is `test_a_header_parameter_reads_underscores_as_hyphens` in `tests/test_core.py`. It uses `if_match`, which has one underscore and no alias. `docs/operations.md` line 102 states the rule: "Underscores become hyphens".
- Fix:       No source change. Add to `tests/test_core.py`:
  ```python
  def test_every_underscore_of_a_name_is_a_hyphen_and_an_alias_is_kept():
      def op(
          self,
          x_api_key: Annotated[str, Header()]        = "",
          tag:       Annotated[str, Header("X_Tag")] = "",
      ) -> None: ...

      plan = plan_for(op)
      assert [spec.wire for spec in plan.headers] == ["x-api-key", "X_Tag"]
  ```
- Trade-off: None. Test only. Checked on the copy: full `tests` gave `1604 passed, 1 skipped`, ruff passed on `src tests examples`, mypy passed. No public name changes.
- Test:      The test above. It fails under M4 and under M5 (`1 failed, 1603 passed` each).

## Elsewhere
### params.header-E1: `Param.alias` docstring is false for `Header`
- Verdict:   confirmed -- `help(Param)` says the name is unchanged and `Header` changes it; no params.base finding covers this
- Final severity: low
- Correction: In `params/base.py`, under `alias`: "`None` uses the parameter name; `Header` sends its underscores as hyphens." Applied with the batch; the suite passes.
- Owner: params.header-E1
- Module:    params.base
- Severity:  low
- Problem:   `Param` documents `alias` as "`None` uses the parameter name unchanged." `Header` inherits the attribute but changes underscores to hyphens. `Header`'s own docstring ("Marks an argument as a request header.") does not say so. A reader of `help(Header)` and its base would expect `if_match` to be sent as `if_match`. Only the `wire_name` method docstring and `docs/operations.md` give the real rule.
- Evidence:  Script run against the snapshot:
  ```python
  from endpoint import Header, Param
  print(Param.__doc__.split("alias : ")[1].split("encoder")[0].strip())
  print("Header().wire_name('if_match') ->", Header().wire_name("if_match"))
  print("Header.__doc__ ->", Header.__doc__)
  ```
  ```
  `str` | `None`
      The wire name, where it differs from the Python parameter name.
      `None` uses the parameter name unchanged.
  Header().wire_name('if_match') -> if-match
  Header.__doc__ -> Marks an argument as a request header.
  ```
  One possible wording in `params/base.py`: "`None` uses the parameter name; `Header` sends its underscores as hyphens."

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| M1 | 19 | `location` returns `Location.QUERY` | full `tests` | caught, 74 failed | |
| M2 | 23 | no hyphenation: `self.alias or python_name` | full `tests` | caught, 1 failed | |
| M3 | 23 | alias ignored | full `tests` | caught, 5 failed | |
| M4 | 23 | alias hyphenated too | full `tests` | survived | params.header-01 |
| M5 | 23 | only the first underscore replaced | full `tests` | survived | params.header-01 |
| M6 | 23 | `alias if alias is not None else ...` | full `tests` | survived | Differs only for `Header(alias="")`, which is not a usable header name. No test needed |
| M7 | 23 | whole result lowercased | full `tests` | caught, 2 failed | |
| M8 | 23 | leading and trailing underscores stripped before hyphenating | full `tests` | survived | Only matters for names like `from_` or `_x`. The docs promise nothing beyond "underscores become hyphens", and pinning `from-` would fix an edge nobody has asked for |

## Considered and kept
- `from_` is sent as `from-`, not `from`. This follows the documented rule literally. `alias="From"` covers it, and no example or test has such a name.
- An alias is not hyphenated. An alias is the exact wire name, and some APIs use underscores in header names.
- `self.alias or ...` treats `alias=""` as no alias. `Param.wire_name` does the same, and an empty header name cannot be sent anyway.
- `Header` overrides `wire_name` rather than the binder special-casing headers. The naming rule stays with the marker it belongs to.
- `location` and `wire_name` live in a module of their own, one class per module, as the owner decided.
- No case folding here. Header names are compared without case in `check_wire_names` (`binding/resolve.py`), and the written case is kept on the wire.

## Unproven
None.
