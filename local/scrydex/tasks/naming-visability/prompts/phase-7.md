# Phase 7. Review Pokémon as the first game

Execute only phase 7 of the naming and visibility sweep. Start at the
repository root. Read [progress.md](../progress.md), the complete
[roadmap](../roadmap.md), [reviewed.md](../reviewed.md) and the matching
examples in [playground.py](../playground.py). Follow the roadmap's working
agreement, offline checks and handoff instructions.

## Incoming handoff

Pending phase 6. The preceding thread must replace this paragraph with
verified context and repair the tasks and checks below. If the log shows
a completed predecessor but this paragraph remains, reconcile the missing
handoff with the actual diff and log before proceeding.

## Scope

`pokemon/`, its offline tests, fixtures and affected importers.

Read the current inventory and original baseline beside progress.md.
Confirm phase 6 is complete. Update progress.md to active before work.
Log partial results and remaining paths after each coherent batch.

## Tasks

1. Trace the game initializer, enums, models, params, namespace, resources, repository and client. Check game-local exports, root aliases, inherited hooks and helpers with plain names. Reconcile every file against the inventory, including modules changed in phase 6.

2. Follow a representative card lookup through the namespace and repository. Preserve supported property chains, query keywords, request keys, model fields and cache behavior. Keep resource implementation details out of the public import lists.

3. Use tests and support payloads to check the resulting behavior. Record which decisions generalize to other games and which depend on Pokémon-specific features.

## Verification

Run `tests/unit/pokemon tests/unit/core tests/unit/test_surface.py` and affected model, storage and example tests. Check client identity and game-local enum paths.

Record exact commands and outcomes in progress.md. Reconcile this scope
with the inventory. For partial or blocked work, keep the resume link on
this phase and record the exact next action. Leave later phases pending.

## Handoff to phase 8

Open and edit [phase 8](phase-8.md) before marking this phase done.
Verify its paths, symbols, assumptions and tests against the current tree.
Repair stale instructions in place and replace its incoming handoff even
if the rest still fits. Update phase 8 with a verified game checklist, exceptions, and the actual remaining game list.

Record the prompt edits and final checkpoint in [progress.md](../progress.md).
Mark phase 7 done and phase 8 ready, move the resume link to phase 8,
and stop. Do not start the successor in this thread.
