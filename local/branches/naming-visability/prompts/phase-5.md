# Phase 5. Review query and event namespaces

Execute only phase 5 of the naming and visibility sweep. Start at the
repository root. Read [progress.md](../progress.md), the complete
[roadmap](../roadmap.md), [reviewed.md](../reviewed.md) and the matching
examples in [playground.py](../playground.py). Follow the roadmap's working
agreement, offline checks and handoff instructions.

## Incoming handoff

Pending phase 4. The preceding thread must replace this paragraph with
verified context and repair the tasks and checks below. If the log shows
a completed predecessor but this paragraph remains, reconcile the missing
handoff with the actual diff and log before proceeding.

## Scope

`query/` and `events/` including their public initializers, renderers, models, dispatchers and tests.

Read the current inventory and original baseline beside progress.md.
Confirm phase 4 is complete. Update progress.md to active before work.
Log partial results and remaining paths after each coherent batch.

## Tasks

1. Trace both namespaces from the root. Keep helper bindings out of public lists and preserve the supported query functions and event callback signatures.

2. Review query.py, lucene.py and sql.py separately. Multiple modules define helpers such as `_clause` and `_render`. Keep unrelated implementations separate and check collisions with existing imports and public builders before renaming.

3. Review event wire models, handler classes, async receiver helpers and hooks. Check model names in schema output, payload field aliases, dispatch registration and patch strings. Preserve external wire keys and protocol behavior.

4. Compare SQL parameters, Lucene escaping, result iteration and event delivery against the baseline. Update consumers and white-box tests with each change.

## Verification

Run `tests/unit/query tests/unit/events tests/unit/test_surface.py` and affected storage tests. Check public lists in a fresh process and compare representative rendered queries and event payloads.

Record exact commands and outcomes in progress.md. Reconcile this scope
with the inventory. For partial or blocked work, keep the resume link on
this phase and record the exact next action. Leave later phases pending.

## Handoff to phase 6

Open and edit [phase 6](phase-6.md) before marking this phase done.
Verify its paths, symbols, assumptions and tests against the current tree.
Repair stale instructions in place and replace its incoming handoff even
if the rest still fits. Pass phase 6 the callable names, callback contracts and client imports that must remain stable.

Record the prompt edits and final checkpoint in [progress.md](../progress.md).
Mark phase 5 done and phase 6 ready, move the resume link to phase 6,
and stop. Do not start the successor in this thread.
