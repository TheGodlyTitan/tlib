# Phase 4 — merge `lib/models/` into `models/`

**Thread 3, alone.** Read `.local/branches/code-placement/upgrade-prompt.md`
and `progress.md` before this file.

Proposal: §8 "Phase 4", §6 moves 3-6. Findings F5, F7.

This phase gets a thread to itself: 36 import rewrites, 2 statement splits, a
facade-ordering trap that fails at *import* time rather than in a test, and a
rule it must not re-break.

## Why

`src/scrydex/lib/models/` holds four modules of Pydantic bases
(`base.py`, `tcg.py`, `entity.py`, `shared.py`) while `src/scrydex/models/`
holds the concrete shared models. One kind of thing, two places. The bases move
up to `models/`; `lib/` keeps the enums, aliases, TCGs and sync.

## Files you may touch

- the four modules under `src/scrydex/lib/models/` and that package's `__init__.py`
- `src/scrydex/models/` — the four arrivals, `__init__.py`, and the six existing modules
- `src/scrydex/lib/__init__.py`
- every file matched by the greps below
- `tests/unit/models/test_model_hierarchy.py`, `tests/unit/test_surface.py`

## Verify the premises before you run anything

```sh
BASES='ScrydexModel|TCGModel|EntityModel|SharedModel|CardEntity|ExpansionEntity|ProductEntity|ListingEntity|is_tcg_base'
grep -rhE "^from scrydex[.]lib import .*($BASES)" src --include='*.py' | wc -l
grep -rhE "^from scrydex[.]lib import .*($BASES)" src --include='*.py' | grep -cE "ScrydexEnum|ApiDate|TCG\b"
```

Must print **36** and **0**. Note `-rh`, not `-rc` — `-rc` prints per-file
counts and the total will look wrong. The `0` is what licenses the blind `sed`:
none of the 36 single-line imports also names an enum, so rewriting the module
path on the whole line is safe.

## The two the grep does not catch

The `0` above only holds for single-line imports. **Two multi-line
`from scrydex.lib import (...)` blocks mix a base with enums** and must be
split by hand into two statements — one to `scrydex.models`, one left on
`scrydex.lib`:

- `src/scrydex/riftbound/models/card.py:12-18` — `CardEntity` beside
  `LanguageCode`, `ListOrEmpty`, `Language`, `ApiDate`
- `src/scrydex/riftbound/models/expansion.py:7-12` — `ExpansionEntity` beside
  `LanguageCode`, `Language`, `ApiDate`

So the phase is **36 rewrites + 2 splits**, not 36. Invoke
**`import-organizing`** for both splits.

## The scripted part

```sh
# 1. move the four modules
git mv src/scrydex/lib/models/base.py   src/scrydex/models/base.py
git mv src/scrydex/lib/models/tcg.py    src/scrydex/models/tcg.py
git mv src/scrydex/lib/models/entity.py src/scrydex/models/entity.py
git mv src/scrydex/lib/models/shared.py src/scrydex/models/shared.py
git rm src/scrydex/lib/models/__init__.py

# 2. rewrite only the lines naming a base, verified above to name no enum
BASES='ScrydexModel|TCGModel|EntityModel|SharedModel|CardEntity|ExpansionEntity|ProductEntity|ListingEntity|is_tcg_base'
grep -rlE "^from scrydex\.lib import .*($BASES)" src --include='*.py' \
  | xargs sed -i -E "/^from scrydex\.lib import .*($BASES)/ s/scrydex\.lib/scrydex.models/"

# 3. the six files now inside models/ must not import their own facade
cd src/scrydex/models
sed -i -E 's/^from scrydex[.]models import TCGModel, SharedModel$/from .tcg import TCGModel\nfrom .shared import SharedModel/' \
  card_image.py card_marketplace.py card_price.py card_variant.py pop_report.py price_trend.py
cd -
```

**Step 3 is not optional.** Step 2 rewrites six files that live *inside*
`src/scrydex/models/` — `card_image.py:6`, `card_marketplace.py:6`,
`card_price.py:13`, `card_variant.py:6`, `pop_report.py:4`, `price_trend.py:3`
— which would leave them importing their own package facade. That is F7, the
finding this phase is supposed to retire, recreated in the same commit.

The four relative imports *inside* the moved modules (`entity.py:4`,
`tcg.py:4`, `shared.py:18`, `shared.py:19`) resolve unchanged. Do not touch
them.

## The by-hand part

4. **`lib/__init__.py`:** drop `from .models import *` at `:13`, and drop the
   nine base names from the `__all__` at `:31-39` — `ScrydexModel`,
   `TCGModel`, `is_tcg_base`, `EntityModel`, `CardEntity`, `ExpansionEntity`,
   `ProductEntity`, `ListingEntity`, `SharedModel`. Leave `:11`
   (`from .common import *`) alone; phase 5 owns it.

5. **`models/__init__.py` — the ordering trap.** Add the four star-imports
   **before** the six existing ones at `:8-13`:

   ```python
   from .base import *
   from .tcg import *
   from .entity import *
   from .shared import *
   from .card_image import *
   ...
   ```

   `card_image` and its five siblings bind `TCGModel` at import time. A
   star-import appended *after* them raises `ImportError` the moment anything
   imports `scrydex` — not in a test, at import. Add the new names to that
   module's `__all__` at `:15-23` too.

6. **The two deep test imports:** `tests/unit/models/test_model_hierarchy.py:35`
   and `tests/unit/test_surface.py:43` both read `from scrydex.lib.models
   import ...`. Point them at `scrydex.models`.

## Check

```sh
.venv/Scripts/python.exe -c "import scrydex"
.venv/Scripts/python.exe -m pytest tests/unit -q
grep -rn "scrydex.lib.models" src tests --include='*.py'
grep -rn "^from scrydex.models import" src/scrydex/models
```

Both greps must be **empty** — the first proves the move landed, the second
proves F7 was not recreated. (Ignore `.pyc` hits; restrict with
`--include='*.py'`.)

`python -c "import scrydex"` is the real check here, and it is the one that
catches a wrong star-import order. Run it before the test suite, not after.

## When it lands

1. Commit phase 4, `progress.md` in the same commit.
2. End of thread 3. Update **`prompts/phase-5.md`** and
   **`prompts/phase-6.md`** per the handoff protocol. Phase 5 edits
   `lib/__init__.py:11`, which sits *above* the line you delete at `:13`, so
   its citation should survive — **re-grep and confirm** rather than assuming,
   and correct the prompt if it moved.
