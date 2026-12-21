# Code-placement upgrade — shared preamble

The work is split into **one prompt per phase** under
`.local/branches/code-placement/prompts/`. This file is the part every thread
needs: the rules, the gates, the interpreter, and the handoff protocol. It is
not a phase. Do not implement anything from this file alone.

**One thread, one or two phases.** There are no subagents — the thread doing
the reading is the thread doing the writing. Never spawn a parallel agent for
any part of a phase; the owner runs the threads one at a time, in order.

## Every thread starts here

1. Read this file.
2. Read `.local/branches/code-placement/progress.md` — the running log and the
   only authority on what has landed. A phase marked `landed` with a gate
   result is done; do not redo it.
3. Read your phase prompt, `prompts/phase-<N>.md`.
4. Read `.local/branches/code-placement/upgrade-proposal.md` only where your
   phase prompt points you at a section. It is 1100 lines; reading it whole
   burns the clean context this split exists to give you.
5. `git status` before you touch anything. An unexpected dirty tree is a
   question for the owner, not something to commit around.

| File | When |
|---|---|
| `progress.md` | always, first |
| `prompts/phase-<N>.md` | always, your phase only |
| `upgrade-proposal.md` | when your phase prompt cites a section |
| `docs/architecture.md` | when your phase changes a facade or an `__all__` |
| `.claude/CLAUDE.md` | always in effect: surgical changes only |
| `notes.md` | superseded by the proposal's §4; read only if the proposal sends you |

Invoke the **`import-organizing`** skill before touching any import block and
**`docstring-writing`** before rewriting any docstring. They own the
conventions this upgrade has to keep.

## Decisions

The proposal's §10 asked eight questions. All eight were answered DEFAULT:

| Q | Answer | Effect |
|---|---|---|
| Q1 | `ListingEntity` stays in `models/entity.py` | **phase 10 skipped** |
| Q2 | collapse `vision/` to `vision.py`, keep it | phase 6 proceeds, moves 22-23 |
| Q3 | `write_atomic` / `prune_folder` become private | `images.py` stays one module |
| Q4 | flatten `lib/common/`, no `models/common/` | phase 5 proceeds |
| Q5 | Lorcana `Language` unchanged | no phase |
| Q6 | share the single `U` member as it stands | phase 7 proceeds |
| Q7 | both `ProductPrice` models stay | no phase |
| Q8 | reverse the `api/ → account/` edge | phase 3 proceeds |

No phase needs a further answer. If a phase prompt tells you a decision is
open, stop and ask the owner rather than picking.

## Thread plan

Phase 0 landed at `768f8d9`. Phase 10 is skipped on Q1.

| Thread | Phases | Prompts | Why paired |
|---|---|---|---|
| 1 | 1, 2 | `phase-1.md`, `phase-2.md` | both deletions with a named replacement; different subtrees |
| 2 | 3, 9 | `phase-3.md`, `phase-9.md` | one-file moves, independent, no facade work — out of numeric order on purpose |
| 3 | 4 | `phase-4.md` | 36 import rewrites plus a facade-ordering trap; alone |
| 4 | 5, 6 | `phase-5.md`, `phase-6.md` | both facade work; 5 **must** follow 4 |
| 5 | 7, 8 | `phase-7.md`, `phase-8.md` | two independent moves, both with tests to relocate |

The only hard ordering is **4 before 5** (both rewrite `lib/__init__.py`).
Everything else is independent, so the owner may re-pair freely — the prompts
are standalone, so a thread can take one phase or two.

Phase 10 has no prompt file: Q1 skipped it. Phase 0 has none either: it landed.
Thread 5 closes the upgrade — `phase-8.md` ends by running the whole acceptance
table rather than handing off.

### Starting a thread

> Read `.local/branches/code-placement/upgrade-prompt.md`, then
> `.local/branches/code-placement/progress.md`, then
> `.local/branches/code-placement/prompts/phase-1.md` and `phase-2.md`.
> Implement those two phases. Do not spawn subagents.

## Gates

The interpreter is **`.venv/Scripts/python.exe`** — the package is not on the
bare `python`'s path, and `python -c "import scrydex"` fails outside the venv.

Every phase, before it is `landed`:

```sh
.venv/Scripts/python.exe -c "import scrydex"
.venv/Scripts/python.exe -m pytest tests/unit -q
```

Both must pass, and the result goes in `progress.md`. `tests/unit` takes about
four minutes and is the **free** group.

**Never run `pytest tests/integration`, `pytest` bare, or `__main__.py`** — the
integration group calls the live API and spends credits.

Your phase prompt also carries a narrower check (a `grep`, a single
`pytest tests/unit/<dir>`). Run that first; it is faster, and it is what proves
*your* change landed rather than that nothing broke.

## Handoff protocol

**This is the part that makes the split work.** Every thread, before it
finishes, does three things:

1. **Commit the phase.** One commit per phase, the phase number in the subject,
   `git mv` for moves so history shows them as moves. Update `progress.md` in
   the same commit — a log written only at the end is a log lost to the outage
   it was meant to survive. A phase is `landed` only once its gate output is
   written in the table.

2. **Update the next phase's prompt with what the baseline did not know.** The
   phase prompts were written before any phase ran, so their `file:line`
   citations drift as earlier phases edit files. Open `prompts/phase-<N+1>.md`
   — and any later prompt whose premises your change touched — and correct:
   - **line numbers** you moved: if your phase edited a file a later phase
     cites, re-grep and rewrite that citation
   - **counts** a later phase checks (`36`, `2`, `8`) if your phase changed one
   - **files** a later phase will have to touch that the baseline did not list
   - **traps** you hit that the later phase will hit too

   Mark every such edit with a trailing `<!-- added by phase N -->` so the next
   thread can tell the baseline from the amendments. If nothing changed for the
   next phase, say so in `progress.md` rather than editing the file.

3. **Record the deviations.** Anything you had to choose that the prompt did
   not specify goes under **Deviations and open questions** in `progress.md`,
   with the reason. Anything wrong that is *not* a placement problem goes under
   **Out-of-scope findings** there and under **Remarks** in
   `upgrade-proposal.md` — and is not fixed.

If you run out of context mid-phase, the **In progress** section of
`progress.md` is what your successor needs: which files are already edited, and
whether they are committed.

## Rules

- **Scope is the move list.** Every changed line traces to a numbered move, a
  numbered deletion, or a step in your phase prompt.
- **Out of scope, do not fix:** the `schema/*.sql` package-data gap
  (`pyproject.toml:71-72`), `Color._missing_` and `GradeValue._missing_`, and
  `sweep`'s single caller. All three are real, all three are in the proposal's
  Remarks, none is a placement problem. The package-data one is the most
  serious thing in the survey — report it, do not bundle it into this branch.
- **No new abstractions.** This upgrade moves code. If a move tempts you into a
  base class, a generic, or a config flag, it is the wrong move.
- **`git mv`, not delete-and-write.**
- Work on branch `code-placement`, off `domain-namespace` at `db30089`. Do not
  push.

## Acceptance criteria — the whole upgrade

Run after the last phase, not per thread:

```sh
P=.local/branches/code-placement/scripts
F="pokemon lorcana mtg gundam one_piece riftbound"
S="models lib config query utils errors core api storage account events images vision"

.venv/Scripts/python.exe $P/import_graph.py --src src --root scrydex --features $F --shared $S
.venv/Scripts/python.exe $P/duplication.py  --src src --root scrydex --features $F --shared $S
```

| Signal | Before | After | Hard? |
|---|---|---|---|
| `duplication.py` exit code | 1 | **0** | yes — phase 7 fails otherwise |
| `duplication.py` `identical_enum_pairs` | 2 | **0** | yes |
| `import_graph.py` `orphans` | 1 (`scrydex.vision.client`) | Exactly `{scrydex.vision}` while Q2 holds, then **0** | yes |
| `import_graph.py` `shared_imports_feature` | 8 — 4 from `vision/types.py`, 4 from `vision/models/matches.py` | Exactly four from `scrydex.vision`, one each to `lorcana`, `mtg`, `pokemon` and `riftbound` | yes — F1 open |
| `import_graph.py` `feature_imports_feature` | 0 | **0** | yes — regression guard |
| `import_graph.py` `cycles` (runtime, cross-package) | 0 | **0** | yes — regression guard |
| `import_graph.py` `facade_cycles` | 8 | **6** | yes — phase 1 retires `scrydex.vision`, phase 5 retires `scrydex.lib`; the six game-package cycles are the house convention and stay |
| `grep -rn "scrydex.lib.models" src tests` | 2 test files | **empty** | yes — phase 4 |
| `grep -rn "^from scrydex.models import" src/scrydex/models` | 0 | **empty** | yes — phase 4 must not recreate F7 |
| `grep -rn "PAGE_SIZE = " src` | 2 | **1** | yes — phase 2 |
| Cross-package deep imports in `src/` | 0 | **0** | yes — the property that makes moves cheap |

**Q2 exception (2026-12-16).** The graph scans source imports only.
Retain the standalone response models and allow no other orphan. Restore
the zero-orphan target as soon as vision has a real source consumer.

**`import_graph.py` keeps exiting 1 after this upgrade, and that is correct.**
`VisionSupertype`'s four edges into four game domains are legal only once a
vision client exists (proposal §4 rule 0; §3 F1). Phases 1 and 6 halve the
finding and reduce it to one declared exception in one module; they do not
close it. Do not "fix" it by widening the rule, deleting the union, or dropping
`vision` from `--shared`.

The last row is the one to re-check by hand, because no script asserts it:

```sh
grep -rnE "^\s*from (scrydex|\.{1,3})[a-z_.]*\.(lib|models|utils|query|config|core|storage|api|account|events)\.[a-z_]+ import" src --include='*.py'
```

must stay empty. Every cross-package import goes through the package facade.

## Report back, per thread

- Which phase(s) landed, with the gate output.
- What you changed in the next phase's prompt, and why.
- Anything added to Remarks.
