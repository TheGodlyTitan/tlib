# Phase 6. Review base classes, clients and root modules

Execute only phase 6 of the naming and visibility sweep. Start at the
repository root. Read [progress.md](../progress.md), the complete
[roadmap](../roadmap.md), [reviewed.md](../reviewed.md) and the matching
examples in [playground.py](../playground.py). Follow the roadmap's working
agreement, offline checks and handoff instructions.

## Incoming handoff

Pending phase 5. The preceding thread must replace this paragraph with
verified context and repair the tasks and checks below. If the log shows
a completed predecessor but this paragraph remains, reconcile the missing
handoff with the actual diff and log before proceeding.

## Scope

`core/`, `clients/`, `images.py`, `vision.py` and `src/scrydex/__init__.py`. Include all affected subclass and caller edits.

Read the current inventory and original baseline beside progress.md.
Confirm phase 5 is complete. Update progress.md to active before work.
Log partial results and remaining paths after each coherent batch.

## Tasks

1. Map base clients, namespaces and resources to their subclasses across the games. For each member distinguish public operations, internal hooks, owner-only helpers and backing state. Check inherited plain members, class constants and overrides of private helpers.

2. Preserve constructor keywords, context managers, async iteration and chained resource calls. Document permitted overrides. Change a base and every affected override or caller in the same working step, including game code when necessary.

3. Review image helpers such as `_write_atomic` and `_prune_folder`. Preserve image behavior, optional vision loading, import order and root aliases. Reconcile wildcard re-exports without adding new supported paths by accident.

4. Review cross-class LU accesses. Prefer existing supported operations and extract genuinely shared behavior without expanding a public client.

## Verification

Run `tests/unit/core tests/unit/clients tests/unit/test_images.py tests/unit/test_surface.py tests/unit/pokemon` and tests for any touched game. Verify a fresh root import preserves the vision loading boundary.

Record exact commands and outcomes in progress.md. Reconcile this scope
with the inventory. For partial or blocked work, keep the resume link on
this phase and record the exact next action. Leave later phases pending.

## Handoff to phase 7

Open and edit [phase 7](phase-7.md) before marking this phase done.
Verify its paths, symbols, assumptions and tests against the current tree.
Repair stale instructions in place and replace its incoming handoff even
if the rest still fits. Give phase 7 the override map, game changes already made, and remaining checks for Pokémon.

Record the prompt edits and final checkpoint in [progress.md](../progress.md).
Mark phase 6 done and phase 7 ready, move the resume link to phase 7,
and stop. Do not start the successor in this thread.
