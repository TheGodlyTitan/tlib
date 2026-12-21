# Phase 1 — delete the orphan and the dead aliases

**Thread 1, first of two.** Read
`.local/branches/code-placement/upgrade-prompt.md` and `progress.md` before
this file. Then phase 2 in the same thread.

Proposal: §8 "Phase 1", §6 Deletions. Findings F1, F2.

## The working tree already holds most of this

`git status` at the time this prompt was written showed phase 1 **started and
uncommitted**:

```
D  src/scrydex/vision/client.py          # staged deletion — correct
 M src/scrydex/vision/models/matches.py  # aliases removed, import rewritten
 M src/scrydex/storage/manager.py          <- NOT phase 1
 M src/scrydex/storage/migrations/migration.py  <- NOT phase 1
```

So: **verify, do not redo.** Diff the two vision files against the spec below.
If they match, commit them. If the tree is clean instead (someone reverted),
do the work from the spec.

**The two `storage/` files are not part of this phase or any other in this
upgrade.** They rewrite `collections.abc` imports to `typing` imports
(`AsyncGenerator`, `Sequence`, `Awaitable`, `Callable` — deprecated aliases)
and add trailing whitespace. Do **not** commit them, do not fix them, do not
revert them. Report them to the owner and leave them in the tree.

## Files you may touch

- `src/scrydex/vision/client.py` — delete
- `src/scrydex/vision/models/matches.py` — three edits

Nothing else.

## The change

1. `git rm src/scrydex/vision/client.py`. It is the one orphan
   `import_graph.py` reports: nothing imports it.

2. In `vision/models/matches.py`, delete the four unused aliases. At `HEAD`
   they are lines 6-9:

   ```python
   import scrydex.riftbound as riftbound
   import scrydex.lorcana as lorcana
   import scrydex.pokemon as pokemon
   import scrydex.mtg as mtg
   ```

   They are four of the eight `shared_imports_feature` edges and no name in
   this module uses them.

3. **Keep the comment at `:4`** — `# one_piece and gundam have no Supertype.`
   It documents `VisionSupertype`, not the aliases. Move it to sit with the
   `VisionSupertype` import.

4. Rewrite `:11` from `from scrydex.vision import VisionSupertype` to
   `from ..types import VisionSupertype`. The module reaching its own package
   facade is what makes `scrydex.vision` one of the eight `facade_cycles`;
   this retires it.

The result (already in the working tree) is:

```python
from scrydex.models import CardImage

# one_piece and gundam have no Supertype.
from ..types import VisionSupertype
from .base import VisionModel
```

Invoke **`import-organizing`** before you accept that block.

## Check

```sh
.venv/Scripts/python.exe -c "import scrydex.vision"
.venv/Scripts/python.exe -m pytest tests/unit/test_surface.py -q
```

`test_surface.py` asserts `vision/` stays importable at `:165` and `:176` —
deleting `client.py` must not break that.

Then the graph:

```sh
P=.local/branches/code-placement/scripts
F="pokemon lorcana mtg gundam one_piece riftbound"
S="models lib config query utils errors core api storage account events images vision"
.venv/Scripts/python.exe $P/import_graph.py --src src --root scrydex --features $F --shared $S
```

- `orphans` → **empty** (was 1)
- `shared_imports_feature` → **4**, all from `vision/types.py` (was 8)
- `facade_cycles` → **7** (was 8)

**It still exits 1, and that is correct.** The four `types.py` edges carry
`VisionSupertype` and are licensed by rule 0. Do not touch `types.py`.

Then the full gate from the preamble.

## When it lands

1. Commit phase 1 (vision files + `progress.md` only — not the `storage/` two).
2. Then run phase 2 in this thread.
3. At the end of the thread, update **`prompts/phase-3.md`** and
   **`prompts/phase-9.md`** (thread 2's pair) per the handoff protocol, and
   tell the owner about the two stray `storage/` files.
