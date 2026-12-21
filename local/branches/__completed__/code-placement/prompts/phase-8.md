# Phase 8 — move the storage helpers into `storage/`

**Thread 5, second of two — the last phase.** Read
`.local/branches/code-placement/upgrade-prompt.md` and `progress.md` before
this file. Phase 7 lands first.

Proposal: §8 "Phase 8", §6 moves 24-25. Finding F10.

## Why

`utils/` is for helpers with no layer of their own. `CardIncludes`,
`includes_filter` and `fresh_filter` all build SQL fragments for storage reads
and are used from nowhere else. They have a layer: it is `storage/`.

## Files you may touch

- `src/scrydex/utils/includes.py` → `src/scrydex/storage/repositories/includes.py`
- `src/scrydex/utils/datetime.py`
- `src/scrydex/utils/__init__.py`
- `src/scrydex/storage/repositories/base.py`, `cards.py`, `coverage.py`, `expansions.py`, `products.py`
- `src/scrydex/storage/repositories/__init__.py`
- `tests/unit/utils/test_includes.py` → `tests/unit/storage/`
- `tests/unit/utils/test_datetime.py`, and a new test file under `tests/unit/storage/`

Nothing else. In particular `src/scrydex/pokemon/repository.py:167` only
*mentions* `fresh_filter` in a comment — leave it.

## The two moves

### `includes.py`

```sh
git mv src/scrydex/utils/includes.py src/scrydex/storage/repositories/includes.py
```

Then:
- drop `from .includes import *` from `utils/__init__.py:3` and
  `"CardIncludes"`, `"includes_filter"` from its `__all__` (`:11`, `:12`)
- `cards.py` is the only consumer — `CardIncludes` at `:18` and `:249`,
  `includes_filter` at `:19` and five call sites. Its import block at `:17-21`
  (`from scrydex.utils import (...)`) becomes a relative
  `from .includes import CardIncludes, includes_filter`
- **do not add them to `storage/repositories/__init__.py`'s `__all__`.**
  Nothing outside the package uses either name, and the facade advertises the
  repository classes, not the fragment builders. If you decide the house
  star-import convention says otherwise, do it and record the reason in
  `progress.md` — but the default here is to keep them off the facade.

### `fresh_filter`

Move the function out of `src/scrydex/utils/datetime.py:19` into
`src/scrydex/storage/repositories/base.py`, **leaving `utcnow` behind** —
`utcnow` is used from `api/http.py` and `api/utils.py:16` and stays shared.

Then:
- drop `"fresh_filter"` from `utils/datetime.py`'s `__all__` (`:10`) and from
  `utils/__init__.py`'s (`:10`)
- add `"fresh_filter"` to `base.py`'s `__all__` (`:17-19`)
- rewrite the four importers to relative imports of `.base`:
  `cards.py:20`, `coverage.py:7`, `expansions.py:19`, `products.py:17`.
  Two of those also import `validate_model` from `scrydex.utils`, which stays
  there — split the statement, do not move `validate_model`.
- `base.py:36` already mentions `fresh_filter` in a docstring; now that the
  function is in the same module, check the sentence still reads correctly.

`base.py` is a class module and `fresh_filter` is a free function. Put it above
`class Repository`, next to the `__all__`, not inside the class. Invoke
**`import-organizing`** for every rewritten block and **`docstring-writing`**
for the moved function's docstring if the module context changes what it should
say.

## The tests

- `git mv tests/unit/utils/test_includes.py tests/unit/storage/test_includes.py`
  and fix its import at `:19`.
- `tests/unit/utils/test_datetime.py` covers both functions. Split the
  `fresh_filter` cases (`:52`, `:56`, `:65`, `:74`, `:81`, `:87`, plus the
  `ids_returned` helper and the module docstring's first paragraph at `:3`)
  into `tests/unit/storage/test_fresh_filter.py`, and leave the `utcnow` cases
  in place. Fix the import at `:21`.

## Check

```sh
.venv/Scripts/python.exe -m pytest tests/unit/storage tests/unit/utils -q
grep -rn "fresh_filter\|includes_filter\|CardIncludes" src --include='*.py'
```

The grep must name **only** `storage/` modules (plus the one comment in
`pokemon/repository.py:167`). No hit under `src/scrydex/utils/`.

Then the full gate from the preamble.

## When it lands — and the upgrade with it

1. Commit phase 8, `progress.md` in the same commit.
2. **Run the whole-upgrade acceptance table** from the preamble's "Acceptance
   criteria" section, including the by-hand cross-package deep-import grep, and
   fill every After column in `progress.md`.
   Recheck the zero-orphan target. Phase 6 still found one orphan, `scrydex.vision`, because the graph excludes the surface test that imports it. Report any remaining mismatch. <!-- added by phase 6 -->
   Keep `vision` in `--shared`. Phase 6 measured four edges from `vision.py` (exit 1), zero without vision (exit 0), and six game facade cycles in both runs. <!-- added by phase 6 -->
3. Report to the owner: which phases landed, the filled acceptance table, the
   deviations, and everything that went to Remarks. There is no next prompt to
   hand off to.
