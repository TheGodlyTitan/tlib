# Phase 7 — share the two identical enums

**Thread 5, first of two.** Read
`.local/branches/code-placement/upgrade-prompt.md` and `progress.md` before
this file. Then phase 8 in the same thread.

Proposal: §8 "Phase 7", §6 moves 17-21, §7 "Should become shared", §10 Q6
(answered: share the single `U` member as it stands). Finding F8.

**This phase owns the one hard script gate in the upgrade:** `duplication.py`
must exit **0** afterwards. It exits 1 today on exactly these two pairs.

## Why

Two enums are defined twice, byte for byte apart from the docstring:

| Enum | Copies |
|---|---|
| `LegalityStatus` | `src/scrydex/lorcana/enums/legalities.py:20-26`, `src/scrydex/pokemon/enums/legalities.py:21-26` |
| `ProductCondition` | `src/scrydex/one_piece/enums/product_condition.py:11-14`, `src/scrydex/pokemon/enums/product_condition.py:11-14` |

`ProductCondition` has a single member, `U = "U"`, with a comment admitting
nobody knows what it means. Q6 says share it as it stands — do not rename it,
do not add members, do not resolve the mystery.

## Files you may touch

- `src/scrydex/lib/legality_status.py`, `src/scrydex/lib/product_condition.py` — new
- `src/scrydex/lib/__init__.py`
- `src/scrydex/lorcana/enums/legalities.py`, `src/scrydex/lorcana/enums/__init__.py`
- `src/scrydex/pokemon/enums/legalities.py`, `src/scrydex/pokemon/enums/product_condition.py`, `src/scrydex/pokemon/enums/__init__.py`
- `src/scrydex/one_piece/enums/product_condition.py`, `src/scrydex/one_piece/enums/__init__.py`

Nothing else. **The four game-package `__init__.py` facades
(`lorcana/__init__.py:34`, `pokemon/__init__.py:39` and `:42`,
`one_piece/__init__.py:35`) keep their `__all__` entries unchanged** — the
names stay bound, they now arrive from `scrydex.lib` through the `enums`
facade. Confirm with the check below rather than editing them.

## The shape

`legalities.py` is **not** a whole-file move. In both games it holds two
classes:

```python
class LegalityFormat(ScrydexEnum):   # per-game — Pokemon has GYM_LEADER, stays
class LegalityStatus(ScrydexEnum):   # identical in both — moves
```

So: extract the `LegalityStatus` body into `src/scrydex/lib/legality_status.py`,
leave `LegalityFormat` where it is, and drop `"LegalityStatus"` from each
module's own `__all__` (`lorcana/enums/legalities.py:8`,
`pokemon/enums/legalities.py:8`).

`product_condition.py` **is** a whole-file move — the file holds nothing else.
`git mv` pokemon's copy to `src/scrydex/lib/product_condition.py` and
`git rm src/scrydex/one_piece/enums/product_condition.py`.

Both new `lib/` modules import `ScrydexEnum` the way phase 5 left the other
ten: `from .enums import ScrydexEnum`, **not** `from scrydex.lib import …`.

The docstrings currently name their game ("A Pokemon TCG sealed price…"). A
shared enum cannot. Rewrite both — invoke **`docstring-writing`**.

## The facade pattern to copy

`src/scrydex/mtg/enums/__init__.py:1-5` is the established pattern for a game
facade re-exporting shared vocabulary:

```python
# Shared vocabulary
from scrydex.lib import (
    LanguageCode,
    Language,
)
```

Do the same in `lorcana/enums/__init__.py`, `pokemon/enums/__init__.py` and
`one_piece/enums/__init__.py`. Their `__all__` entries (`lorcana:21`,
`pokemon:33` and `:36`, `one_piece:37`) stay as they are. Invoke
**`import-organizing`**.

`lib/__init__.py` gains two star-imports and two entries in `__all__` (currently lines 23-39). <!-- added by phase 5 -->
Keep `.enums` first at line 8. The shared enums at lines 11-20 import their base directly, so no sibling depends on facade binding order. <!-- added by phase 5 -->
Place `.product_condition` then `.legality_status` before `.grading_company` to keep descending length. Leave `Language` and `LanguageCode` bound outside `__all__`. <!-- added by phase 5 -->

## Check

```sh
.venv/Scripts/python.exe -m pytest tests/unit/pokemon tests/unit/one_piece tests/unit/lorcana tests/unit/models -q
.venv/Scripts/python.exe -c "from scrydex.pokemon import LegalityStatus, ProductCondition"
.venv/Scripts/python.exe -c "from scrydex.lorcana import LegalityStatus"
.venv/Scripts/python.exe -c "from scrydex.one_piece import ProductCondition"
```

The three `-c` lines are what prove the facades still bind the names — the
`__all__` entries you deliberately did not edit.

Then the hard gate:

```sh
P=.local/branches/code-placement/scripts
F="pokemon lorcana mtg gundam one_piece riftbound"
S="models lib config query utils errors core api storage account events images vision"
.venv/Scripts/python.exe $P/duplication.py --src src --root scrydex --features $F --shared $S
echo "exit: $?"
```

**Exit 0, `identical_enum_pairs` 0.** Anything else and the phase is not done.

Then the full gate from the preamble.

## When it lands

1. Commit phase 7, `progress.md` in the same commit.
2. Then run phase 8 in this thread.
3. Phase 8 is the last phase. At the end of the thread, run the **whole-upgrade
   acceptance table** from the preamble and fill it in — there is no later
   prompt to hand off to.
