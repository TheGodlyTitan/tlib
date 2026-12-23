# Phase 1. Inventory the tree and capture the baseline

Execute only phase 1 of the naming and visibility sweep. Start at the
repository root. Read [progress.md](../progress.md), the complete
[roadmap](../roadmap.md), [reviewed.md](../reviewed.md) and the matching
examples in [playground.py](../playground.py). Follow the roadmap's working
agreement, offline checks and handoff instructions.

## Incoming handoff

First implementation thread. Verify the checkout and working changes
against the planning observations. Establish a fresh baseline even if
earlier review threads recorded passing tests.

## Scope

All of `src/scrydex/` and `tests/`. Write planning evidence only. Leave production code and tests unchanged.

Update progress.md to active before work.
Log partial results and remaining paths after each coherent batch.

## Tasks

1. Recount files from disk and Git, including untracked work. Create `inventory.md` beside progress.md. Give each Python file one primary phase, its review state and any findings. Group clean files by directory only if the exact file list remains recoverable. Include package initializers, conftests, support code and integration tests. Record non-Python references separately.

2. Use an AST scan plus reference searches. Separate module declarations from class members and locals. Include async functions, type aliases, constants, nested classes, mangled names, missing or dynamic export lists, star imports and accidental bindings. Inspect plain members too. Identify external callers, inherited overrides, documented hooks and strings used for lookup. Record the rule, proposed ruling, consumers and risk for each candidate group.

3. Create `baseline.md` alongside the inventory. Capture the revision, dirty paths, Python version, test results and reproducible scan commands. Save the actual sorted names by supported namespace, alias identities, documented paths, public keywords and representative member contracts. Compare with the latest available release evidence and explain gaps. Keep this original snapshot intact.

4. Map dependencies to phases 2–10. Flag decisions about compatibility, test-only names and persisted references. Include new domains in the appropriate prompt.

## Verification

Run the full unit suite, surface tests and integration collection using the roadmap commands. Reconcile the file manifest with disk and check each promised namespace in a fresh interpreter. Record existing failures separately.

Record exact commands and outcomes in progress.md. Reconcile this scope
with the inventory. For partial or blocked work, keep the resume link on
this phase and record the exact next action. Leave later phases pending.

## Handoff to phase 2

Open and edit [phase 2](phase-2.md) before marking this phase done.
Verify its paths, symbols, assumptions and tests against the current tree.
Repair stale instructions in place and replace its incoming handoff even
if the rest still fits. Give phase 2 the exact export lists, unresolved compatibility questions and locations of the baseline and inventory.

Record the prompt edits and final checkpoint in [progress.md](../progress.md).
Mark phase 1 done and phase 2 ready, move the resume link to phase 2,
and stop. Do not start the successor in this thread.
