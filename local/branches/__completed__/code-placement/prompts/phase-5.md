# Phase 5 — flatten `lib/common/` into `lib/`

**Thread 4, first of two.** Read
`.local/branches/code-placement/upgrade-prompt.md` and `progress.md` before
this file. Then phase 6 in the same thread.

**Phase 4 must be landed first** — both phases rewrite `lib/__init__.py`.
Confirm phase 4 is `landed` in `progress.md` before you start. If it is not,
stop and tell the owner.

Proposal: §8 "Phase 5", §6 moves 5-14, §10 Q4 (answered: flatten, and do **not** <!-- added by phase 4 -->
create `models/common/`). Findings F6, F7.

## Why

`lib/common/` is a folder named for the fact that its contents are shared,
inside a package whose entire purpose is shared vocabulary. The nesting carries
no information. Ten enum modules move up one level.

## Files you may touch

- the ten modules under `src/scrydex/lib/common/` and that package's `__init__.py`
- `src/scrydex/lib/__init__.py`
- `tests/unit/lib/test_common.py`, `tests/unit/models/test_tcg_models.py`

Nothing else.

## The scripted part

```sh
for m in card_condition currency_code grade_value grading_company image_size \
         image_type language marketplace price_type trend_period; do
  git mv "src/scrydex/lib/common/$m.py" "src/scrydex/lib/$m.py"
done
git rm src/scrydex/lib/common/__init__.py

# retire F7 in the same pass: the ten no longer reach their own facade
sed -i 's/^from scrydex\.lib import ScrydexEnum$/from .enums import ScrydexEnum/' \
  src/scrydex/lib/{card_condition,currency_code,grade_value,grading_company,image_size,image_type,language,marketplace,price_type,trend_period}.py
```

The `sed` is the F7 half: each of the ten currently imports `ScrydexEnum` from
`scrydex.lib`, its own package facade. Now that they sit directly in `lib/`,
`from .enums import ScrydexEnum` is the direct import, and the `scrydex.lib`
component drops out of `import_graph.py`'s `facade_cycles`.

## The by-hand part

**`lib/__init__.py:11`** currently reads `from .common import *`. Replace that
one line with ten star-imports, in the order the modules are listed above or
whatever order `import-organizing` dictates — **but check for a binding
order problem the way phase 4 had to.** Any of the ten that reads a name bound
by another must come after it. Invoke **`import-organizing`**.

Keep the names in `__all__` at `:14-30` unchanged. The same names are bound from <!-- added by phase 4 -->
flatter paths. Note that `Language` and `LanguageCode` are bound but not listed
there today (`core/resource.py:31` imports them) — that is pre-existing and <!-- added by phase 2 -->
out of scope. Do not "fix" it.

**The two deep test imports:** `tests/unit/lib/test_common.py:37` and
`tests/unit/models/test_tcg_models.py:23` reach into `scrydex.lib.common`.
Point them at the new paths. Consider whether `test_common.py` still deserves
that filename now that `common/` is gone — renaming it is in scope if the
name is now a lie; note the decision in `progress.md`.

## Check

```sh
.venv/Scripts/python.exe -c "import scrydex"
.venv/Scripts/python.exe -m pytest tests/unit/lib tests/unit/models -q
grep -rn "lib.common\|lib/common" src tests --include='*.py'
```

The grep must be **empty**. Then the graph:

```sh
P=.local/branches/code-placement/scripts
F="pokemon lorcana mtg gundam one_piece riftbound"
S="models lib config query utils errors core api storage account events images vision"
.venv/Scripts/python.exe $P/import_graph.py --src src --root scrydex --features $F --shared $S
```

`facade_cycles` must drop by one — the `scrydex.lib` component is gone. With
phase 1 also landed it should now read **6**, all six being game packages,
which are the house convention and stay.

Then the full gate from the preamble.

## When it lands

1. Commit phase 5, `progress.md` in the same commit.
2. Then run phase 6 in this thread.
3. At the end of the thread, update **`prompts/phase-7.md`** and
   **`prompts/phase-8.md`** per the handoff protocol. Phase 7 adds two modules
   to `lib/` and re-exports them from `lib/__init__.py`, so whatever you learn
   about that facade's star-import ordering belongs in phase 7's prompt.
