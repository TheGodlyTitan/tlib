# Phase 4. Review transport, storage and utilities

Execute only phase 4 of the naming and visibility sweep. Start at the
repository root. Read [progress.md](../progress.md), the complete
[roadmap](../roadmap.md), [reviewed.md](../reviewed.md) and the matching
examples in [playground.py](../playground.py). Follow the roadmap's working
agreement, offline checks and handoff instructions.

## Incoming handoff

Pending phase 3. The preceding thread must replace this paragraph with
verified context and repair the tasks and checks below. If the log shows
a completed predecessor but this paragraph remains, reconcile the missing
handoff with the actual diff and log before proceeding.

## Scope

`api/`, `account/`, `storage/` and `utils/` plus related tests and fixtures.

Read the current inventory and original baseline beside progress.md.
Confirm phase 3 is complete. Update progress.md to active before work.
Log partial results and remaining paths after each coherent batch.

## Tasks

1. Trace backend helpers, module constants, retry and cache defaults, logging helpers, repository methods and class-owned state. Check who reads or overrides each limit before changing its spelling.

2. Where unrelated classes use one private operation, extract only the shared logic into its owning module or use an existing backend interface. Keep the supported storage and configuration entry points intact.

3. Inspect the explicit migrations/registry.py tuple (v001 through v007), registered step names, SQL references, persisted keys and patch targets. Preserve historical migrations and database formats. Update lookup sites with any safe renames. Record persistence-sensitive exceptions.

4. Exercise temporary or in-memory storage and existing fakes only. Verify account and API behavior without live requests.

## Verification

Run `tests/unit/api tests/unit/account tests/unit/storage tests/unit/utils tests/unit/test_surface.py` and affected cache tests. Check test_migrations.py coverage of registered step modules and recording of cache hits.

Record exact commands and outcomes in progress.md. Reconcile this scope
with the inventory. For partial or blocked work, keep the resume link on
this phase and record the exact next action. Leave later phases pending.

## Handoff to phase 5

Open and edit [phase 5](phase-5.md) before marking this phase done.
Verify its paths, symbols, assumptions and tests against the current tree.
Repair stale instructions in place and replace its incoming handoff even
if the rest still fits. Tell phase 5 about storage and API callers of query or event helpers and any string-based lookup constraints.

Record the prompt edits and final checkpoint in [progress.md](../progress.md).
Mark phase 4 done and phase 5 ready, move the resume link to phase 5,
and stop. Do not start the successor in this thread.
