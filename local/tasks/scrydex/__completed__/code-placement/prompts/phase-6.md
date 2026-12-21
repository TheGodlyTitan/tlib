# Phase 6 — collapse `vision/` into `vision.py`

**Thread 4, second of two.** Read
`.local/branches/code-placement/upgrade-prompt.md` and `progress.md` before
this file. Phase 5 lands first.

Proposal: §8 "Phase 6", §6 moves 22-23, §10 Q2 (answered: **collapse and
keep**, not delete). Findings F1, F2.

## Why

Rule 7: a feature nothing imports stays one module. Nothing in the SDK imports
`vision/` — there is no vision client yet. Seven modules of placeholder models
become one.

## Files you may touch

- everything under `src/scrydex/vision/` — all of it becomes one file
- `src/scrydex/vision.py` — new
- `tests/unit/test_surface.py`

Nothing else.

## The change

After phase 1 the folder holds:

```
src/scrydex/vision/__init__.py
src/scrydex/vision/types.py
src/scrydex/vision/models/__init__.py
src/scrydex/vision/models/base.py
src/scrydex/vision/models/analysis.py
src/scrydex/vision/models/matches.py
src/scrydex/vision/models/response.py
```

All of it becomes `src/scrydex/vision.py`: the four model classes, the four
`Vision*` types and `VisionSupertype`. Use `git mv` for the file that
contributes the most content so history shows the collapse as a move, then
fold the rest in.

Keep `from scrydex.models import ScrydexModel` from `vision/models/base.py:4`. <!-- added by phase 4 -->

**Keep `VisionSupertype`'s four domain imports**, and keep the comment that
travels with them — `# one_piece and gundam have no Supertype.`, phase 1 moved
it to sit with the import. Those four edges are the declared exception: they
are legal under rule 0 only once a vision client exists, which is why
`import_graph.py` keeps exiting 1 after this phase. That is correct. Do not
delete the union to make the script green.

Invoke **`import-organizing`** for the merged import block and
**`docstring-writing`** for the merged module docstring — seven docstrings
become one, and the result has to say what the module is rather than
concatenating what each file said.

## The trap in `test_surface.py`

`tests/unit/test_surface.py:233` is <!-- added by phase 4 -->
`@pytest.mark.parametrize("package", ("core", "query"))` on
`test_the_shared_layer_imports_no_tcg_and_no_client`.

**Do not add `vision` to that list.** The test asserts the named package
imports no game; `vision` imports four by construction. Adding it makes this
phase red for a reason the phase is not allowed to fix.

**Do** add the eight kind folders the test does not yet cover: `storage`,
`api`, `config`, `lib`, `models`, `utils`, `errors`, `__about__`. `vision` is
left to `import_graph.py`, which classifies by argument rather than by name.

Handle `errors.py` and `__about__.py` as files. The current directory scan silently skips both. <!-- added by phase 4 -->

The two existing references at `:165` (the `"vision"` entry in the
not-promised list) and `:175-176`
(`test_vision_is_still_importable_just_not_promised`) must keep passing —
`import_module("scrydex.vision")` resolves to a module just as it resolved to a
package, so neither should need an edit. Confirm rather than assume.

## Check

```sh
.venv/Scripts/python.exe -c "import scrydex.vision"
.venv/Scripts/python.exe -m pytest tests/unit/test_surface.py -q
```

Then the graph:

```sh
P=.local/branches/code-placement/scripts
F="pokemon lorcana mtg gundam one_piece riftbound"
S="models lib config query utils errors core api storage account events images vision"
.venv/Scripts/python.exe $P/import_graph.py --src src --root scrydex --features $F --shared $S
```

`shared_imports_feature` must read **four**, all from the one module (was 8;
phase 1 deleted the four dead ones). The script still exits 1 on those four.
With `vision` dropped from `--shared` it exits **0** — run it both ways and
record both in `progress.md`.

F1 is **halved and reduced to one declared exception, not closed.** F2 is
closed.

Then the full gate from the preamble.

## When it lands

1. Commit phase 6, `progress.md` in the same commit.
2. End of thread 4. Update **`prompts/phase-7.md`** and
   **`prompts/phase-8.md`** per the handoff protocol.
