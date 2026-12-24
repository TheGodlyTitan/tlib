# operations.decorators
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 139 | get sends POST | `pytest -x` (full) | caught (pytest) | - |
| 2 | 145 | post sends PUT | `pytest -x` (full) | caught (pytest) | - |
| 3 | 151 | put sends PATCH | `pytest -x` (full) | caught (pytest) | - |
| 4 | 157 | patch sends PUT | `pytest -x` (full) | caught (pytest) | - |
| 5 | 163 | delete sends GET | `pytest -x` (full) | caught (pytest) | - |
| 6 | 121 | operation drops response= | `pytest -x` (full) | caught (pytest) | `-x` stopped at a collection error. With `--continue-on-collection-errors`: 9 failed, 6 errors. |
| 7 | 122 | operation drops unwrap= | `pytest -x` (full) | caught (pytest) | - |
| 8 | 123 | operation drops status= | `pytest -x` (full) | caught (pytest) | - |
| 9 | 124 | operation drops errors= | `pytest -x` (full) | caught (pytest) | - |
| 10 | 125 | operation drops auth= | `pytest -x` (full) | caught (pytest) | - |
| 11 | 126 | operation drops media_type= | `pytest -x` (full) | caught (pytest) | - |
| 12 | 127 | operation drops headers= | `pytest -x` (full) | caught (pytest) | - |
| 13 | 128 | operation drops retry= | `pytest -x` (full) | caught (pytest) | - |
| 14 | 129 | operation drops next_page= | `pytest -x` (full) | caught (pytest) | - |
| 15 | 131 | operation drops formats= | `pytest -x` (full) | caught (pytest) | - |
| 16 | 130 | operation drops page_limit= | `pytest -x` (full) | caught (pytest) | - |
| 17 | 136 | get default path '' | `pytest -x` (full) | survived | Does not matter: `PathTemplate.join` gives the same template for `""` and `"/"` under `/items`, `/items/` and an empty prefix (script run). |

## Considered and kept
- `errors={}` and `headers={}` as defaults: `BaseOperation.__init__` copies both with `dict()`.
- `cast("Declarator", decorate)`: the overloads cannot be written on a local function.
- `OperationOptions` repeats the parameter list of `__call__`. `tests/test_core.py` (line 453) checks the two against each other.
- Only five method shortcuts. The docstring says any other method is named in the general form.

## Unproven
None.
