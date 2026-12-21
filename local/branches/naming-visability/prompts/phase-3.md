# Phase 3. Review shared types, configuration and errors

Execute only phase 3 of the naming and visibility sweep. Start at the
repository root. Read [progress.md](../progress.md), the complete
[roadmap](../roadmap.md), [reviewed.md](../reviewed.md) and the matching
examples in [playground.py](../playground.py). Follow the roadmap's working
agreement, offline checks and handoff instructions.

## Incoming handoff

Pending phase 2. The preceding thread must replace this paragraph with
verified context and repair the tasks and checks below. If the log shows
a completed predecessor but this paragraph remains, reconcile the missing
handoff with the actual diff and log before proceeding.

## Scope

`lib/`, `models/`, `config/`, `errors.py` and `__about__.py` under `src/scrydex`, plus their consumers and tests.

Read the current inventory and original baseline beside progress.md.
Confirm phase 2 is complete. Update progress.md to active before work.
Log partial results and remaining paths after each coherent batch.

## Tasks

1. Start with shared enums, aliases, validators and model helpers. Check candidates such as `_log_unknown`, `_slashes_to_dashes` and `_clip`. Trace decorator registration and forward references before renaming.

2. Inspect `models/shared.py` for reconstruction functions such as `_restore_scoped`. Existing serialized data may resolve a function by module and name. Prove old data still loads or preserve the binding and log the exception.

3. Review model fields, generated constructor arguments, private attributes, serialization aliases, error subclasses, constants and version metadata. Preserve validation, serialization, enum identity, error strings and version discovery. Keep Python protocol spellings.

4. Check local export lists against actual consumers and wildcard imports. Verify shared modules remain independent of game clients.

## Verification

Run `tests/unit/lib tests/unit/models tests/unit/config tests/unit/test_surface.py` plus affected exception and serialization tests. Compare representative model dumps and any affected round trips.

Record exact commands and outcomes in progress.md. Reconcile this scope
with the inventory. For partial or blocked work, keep the resume link on
this phase and record the exact next action. Leave later phases pending.

## Handoff to phase 4

Open and edit [phase 4](phase-4.md) before marking this phase done.
Verify its paths, symbols, assumptions and tests against the current tree.
Repair stale instructions in place and replace its incoming handoff even
if the rest still fits. Give phase 4 the final shared names, sentinel behavior and consumers in API or storage code.

Record the prompt edits and final checkpoint in [progress.md](../progress.md).
Mark phase 3 done and phase 4 ready, move the resume link to phase 4,
and stop. Do not start the successor in this thread.
