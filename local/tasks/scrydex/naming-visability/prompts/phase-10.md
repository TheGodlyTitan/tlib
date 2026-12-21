# Phase 10. Verify coverage and close the sweep

Execute only phase 10 of the naming and visibility sweep. Start at the
repository root. Read [progress.md](../progress.md), the complete
[roadmap](../roadmap.md), [reviewed.md](../reviewed.md) and the matching
examples in [playground.py](../playground.py). Follow the roadmap's working
agreement, offline checks and handoff instructions.

## Incoming handoff

Pending phase 9. The preceding thread must replace this paragraph with
verified context and repair the tasks and checks below. If the log shows
a completed predecessor but this paragraph remains, reconcile the missing
handoff with the actual diff and log before proceeding.

## Scope

All of `src/scrydex/` and `tests/`, the inventory, baseline and handoff records.

Read the current inventory and original baseline beside progress.md.
Confirm phase 9 is complete. Update progress.md to active before work.
Log partial results and remaining paths after each coherent batch.

## Tasks

1. Rebuild the file manifest from the current tree. Reconcile additions, removals and moves. Re-run the phase 1 scans, including public members, private overrides and cross-class references. Resolve missed items with focused tests and update the inventory.

2. Compare supported paths, public signatures, aliases and documented behavior with the original baseline. Review every difference and every exception. Keep compatibility-sensitive bindings unless a change was explicitly accepted.

3. Consolidate regression checks in existing offline tests. Cover objective rules such as resolved exports and protected names. Leave audience judgments to human review. Avoid a blanket regex ban on underscores.

4. Review the complete scoped diff and run the final checks. Report coverage totals, compatibility decisions, justified exceptions, tests and any unverified behavior. If work remains, keep this phase active and give the next thread an exact restart point.

## Verification

Run all roadmap checks, including full unit tests, both collections, surface checks, Ruff on touched Python files, the playground and diff checks. Require zero unreviewed paths, unexplained API changes or unresolved regressions.

Record exact commands and outcomes in progress.md. Reconcile this scope
with the inventory. For partial or blocked work, keep the resume link on
this phase and record the exact next action. Leave later phases pending.

## Closeout

Close progress.md with a final summary and no next phase only after verification. Otherwise update this prompt’s incoming section with the outstanding work.

Update [progress.md](../progress.md) with the final coverage counts,
remaining limitations and verification results. Mark the sweep complete
only when the closeout checks pass. There is no successor prompt.
