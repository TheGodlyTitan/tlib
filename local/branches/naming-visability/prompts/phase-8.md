# Phase 8. Review every remaining game

Execute only phase 8 of the naming and visibility sweep. Start at the
repository root. Read [progress.md](../progress.md), the complete
[roadmap](../roadmap.md), [reviewed.md](../reviewed.md) and the matching
examples in [playground.py](../playground.py). Follow the roadmap's working
agreement, offline checks and handoff instructions.

## Incoming handoff

Pending phase 7. The preceding thread must replace this paragraph with
verified context and repair the tasks and checks below. If the log shows
a completed predecessor but this paragraph remains, reconcile the missing
handoff with the actual diff and log before proceeding.

## Scope

`gundam/`, `lorcana/`, `mtg/`, `one_piece/`, `riftbound/` and any additional game found in the inventory.

Read the current inventory and original baseline beside progress.md.
Confirm phase 7 is complete. Update progress.md to active before work.
Log partial results and remaining paths after each coherent batch.

## Tasks

1. Process one game at a time. Compare its initializer, client, namespace, inherited resources, shared storage repositories, models, aliases, constants and overrides with the phase 7 checklist. Record a checkpoint for each game, including clean ones. None of these five games has a dedicated repository module at b63b8ec. Review the historical repository removals in baseline.md without assuming compatibility aliases exist.

2. Respect each game’s own vocabulary and supported features. Preserve distinct enums where required and identity for intentionally shared types. Trace inherited methods even in files with no module-level LU declarations.

3. Use shared parametrized tests and game payloads where dedicated test folders are absent. Add a focused offline case for a changed behavior boundary that lacks coverage. Keep shared code independent of individual games.

## Verification

Run `tests/unit/core tests/unit/models tests/unit/test_surface.py` and any game-specific tests. Verify each game imports, resolves its listed names and passes its own representative offline case. Run the full unit suite after all games.

Record exact commands and outcomes in progress.md. Reconcile this scope
with the inventory. For partial or blocked work, keep the resume link on
this phase and record the exact next action. Leave later phases pending.

## Handoff to phase 9

Open and edit [phase 9](phase-9.md) before marking this phase done.
Verify its paths, symbols, assumptions and tests against the current tree.
Repair stale instructions in place and replace its incoming handoff even
if the rest still fits. Provide phase 9 a game-by-game record of affected fixtures, white-box imports, patch targets and coverage gaps.

Record the prompt edits and final checkpoint in [progress.md](../progress.md).
Mark phase 8 done and phase 9 ready, move the resume link to phase 9,
and stop. Do not start the successor in this thread.
