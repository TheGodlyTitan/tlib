# Naming and visibility implementation roadmap

Apply [reviewed.md](reviewed.md) across `src/scrydex/` and `tests/`.
Use [playground.py](playground.py) for examples and [notes.md](notes.md)
for the original proposal. The sketch's fictional names and file locations
are illustrative. Preserve the SDK's supported behavior.

## Starting a thread

From the repository root, give the next thread this instruction.

> Read .local/branches/naming-visability/progress.md and roadmap.md in that
> directory. Resume the active phase or start the next ready prompt. Execute
> that phase only, including verification, progress updates and repair of
> the following prompt. Stop at the handoff.

Run phases in order, one thread at a time. All paths in commands are relative
to the repository root. Planning files live under
`.local/branches/naming-visability/`. These files are Git-ignored. Keep the
same workspace between threads or transfer the whole planning directory
along with the corresponding working changes. A checkout alone cannot
restore this history.

## Sequence

| Phase | Ownership |
| --- | --- |
| [1. Inventory the tree and capture the baseline](prompts/phase-1.md) | All of `src/scrydex/` and `tests/`. Write planning evidence only. Leave production code and tests unchanged. |
| [2. Protect the public contract before renaming](prompts/phase-2.md) | `tests/unit/test_surface.py` and focused offline tests for supported behavior. Read all public namespace initializers. |
| [3. Review shared types, configuration and errors](prompts/phase-3.md) | `lib/`, `models/`, `config/`, `errors.py` and `__about__.py` under `src/scrydex`, plus their consumers and tests. |
| [4. Review transport, storage and utilities](prompts/phase-4.md) | `api/`, `account/`, `storage/` and `utils/` plus related tests and fixtures. |
| [5. Review query and event namespaces](prompts/phase-5.md) | `query/` and `events/` including their public initializers, renderers, models, dispatchers and tests. |
| [6. Review base classes, clients and root modules](prompts/phase-6.md) | `core/`, `clients/`, `images.py`, `vision.py` and `src/scrydex/__init__.py`. Include all affected subclass and caller edits. |
| [7. Review Pokémon as the first game](prompts/phase-7.md) | `pokemon/`, its offline tests, fixtures and affected importers. |
| [8. Review every remaining game](prompts/phase-8.md) | `gundam/`, `lorcana/`, `mtg/`, `one_piece/`, `riftbound/` and any additional game found in the inventory. |
| [9. Sweep tests and support code](prompts/phase-9.md) | Every file under `tests/`, including root and nested conftests, unit and integration modules, support helpers and payload references. |
| [10. Verify coverage and close the sweep](prompts/phase-10.md) | All of `src/scrydex/` and `tests/`, the inventory, baseline and handoff records. |

## Working agreement

1. Read the applicable AGENTS.md, current progress entry, incoming notes,
   reviewed rules and relevant skills. Inspect `git status --short`,
   `git branch --show-current`, `git rev-parse --short HEAD` and the actual
   diff. Compare with the last checkpoint. Reconcile drift before editing.
   Do not assume the branch name matches the planning directory.
2. Set the phase to **active** in [progress.md](progress.md) before work.
   Verify completed changes still exist before resuming. Record a checkpoint
   after each coherent group of edits so an interrupted thread can recover.
3. Run relevant tests before editing. Follow each rename through definitions,
   direct and wildcard imports, annotations, decorators, callers, overrides,
   dynamic lookups, patch strings and tests. Update dependent references
   together even across phase boundaries. Record that overlap for later review.
4. Apply all eight rules in each owned area. Review export lists, standalone
   names, class members, hooks, shared logic, protocols, tests and constants.
   A search hit is a candidate. Check actual ownership and use before editing.
   Leave clean files alone. Avoid unrelated cleanup and directory moves.
5. Preserve supported paths through root-listed namespaces, member contracts,
   keyword names, wire formats, persisted data and Python or framework hooks.
   Retain a compatibility binding if needed. Record the evidence and ruling.
   If a choice would break supported behavior, leave it intact and flag the
   decision for the user. Continue independent work.
6. Update the phase 1 inventory as you go. Record each finding as fixed,
   verified clean, retained with reason, or open with owner and next action.
   Preserve the original baseline. Log new evidence separately.
7. Rerun focused checks after edits. Run the full unit suite for shared
   behavior or import changes and wherever the prompt requires it. Repair
   regressions introduced by the phase. Keep unrelated working changes
   untouched. Record commit IDs if available, otherwise list uncommitted paths.
   This roadmap requires no branch switch, commit or force-add.

## Offline verification

Use the project's virtual environment in PowerShell. For a focused run,
put the prompt's space-separated test paths between `pytest` and `-q`.
Verify each location first. If it moved, find the equivalent tests and
repair the prompt. Record the exact replacement.

```powershell
.venv/Scripts/python.exe -c "import scrydex; print(scrydex.__file__)"
.venv/Scripts/python.exe -m pytest tests/unit/test_surface.py -q
.venv/Scripts/python.exe -m pytest tests/unit --collect-only -q
.venv/Scripts/python.exe -m pytest tests/integration --collect-only -q
.venv/Scripts/python.exe -m pytest tests/unit -q
.venv/Scripts/python.exe .local/branches/naming-visability/playground.py
git diff --check -- src/scrydex tests
git diff --cached --check -- src/scrydex tests
```

Confirm the import resolves to this checkout. For changed Python files run
`.venv/Scripts/ruff.exe check` followed by their explicit paths, including
new files. Inspect untracked files separately. Save phase 1 collection IDs
beside the baseline for comparison. Follow [tests/README.md](../../../tests/README.md).
Bare pytest and live integration runs can spend credits. Limit integration
verification to offline collection and static review unless separately
authorized. Report that limitation.

## Required handoff

- **Interrupted or blocked.** Keep this phase active or blocked. Update its
  progress entry and incoming notes with the last verified step, pending
  changes, failure evidence and exact restart command. Keep later phases
  pending. Do not treat a partial run as a pass.
- **Before completion.** Open the next prompt and inspect its actual target
  files, symbols, dependencies and test paths. Fix stale instructions in the
  body, remove completed work, add discovered work and adjust checks. Update
  any later prompt whose assumptions are already known to be wrong.
- **Always edit the next prompt.** Replace its incoming placeholder with
  the preceding phase number, revision or working state, verified facts,
  changes to scope, outstanding risks and first concrete action. If the body
  still fits, record what was checked and why it stands. Preserve valid earlier
  handoff details. Never use a generic “no changes” entry.
- **Finish in progress.md.** Record the checks and outcomes, inventory
  coverage, decisions and exact next-prompt edits. Only then mark the phase
  done, make its successor ready and update the resume link. If no edits were
  needed, record evidence for that conclusion. Stop before starting new work.
- **Final phase.** Reconcile the complete inventory and close the log in
  place of a successor prompt. Leave the sweep open if any work remains.
