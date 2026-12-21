# Phase 9. Sweep tests and support code

Execute only phase 9 of the naming and visibility sweep. Start at the
repository root. Read [progress.md](../progress.md), the complete
[roadmap](../roadmap.md), [reviewed.md](../reviewed.md) and the matching
examples in [playground.py](../playground.py). Follow the roadmap's working
agreement, offline checks and handoff instructions.

## Incoming handoff

Pending phase 8. The preceding thread must replace this paragraph with
verified context and repair the tasks and checks below. If the log shows
a completed predecessor but this paragraph remains, reconcile the missing
handoff with the actual diff and log before proceeding.

## Scope

Every file under `tests/`, including root and nested conftests, unit and integration modules, support helpers and payload references.

Read the current inventory and original baseline beside progress.md.
Confirm phase 8 is complete. Update progress.md to active before work.
Log partial results and remaining paths after each coherent batch.

## Tasks

1. Reconcile every test path with the inventory even if an earlier phase already changed it. Separate compatibility tests from white-box tests. Use supported paths for the former and keep necessary backend access explicit in the latter.

2. Apply plain standalone names to ordinary test helpers. Preserve pytest discovery, fixture injection by name, marker and plugin hooks, parametrization IDs and required protocol names. Check for collection collisions and fixture shadowing. Give reusable support modules deliberate exports. Avoid imposing SDK export lists on pytest collection modules.

3. Search patch strings, monkeypatch targets, assertions about names, serialized references and sample payloads for stale spellings. Keep external payload keys intact. Preserve integration cost accounting and skip behavior.

4. Compare collected node IDs with the phase 1 baseline. Explain every removal or rename and check new tests cover their intended cases.

## Verification

Run unit and integration collection separately, then the full unit suite. Check fixture resolution, ledger tests and clean imports. Do not execute live integration tests.

Record exact commands and outcomes in progress.md. Reconcile this scope
with the inventory. For partial or blocked work, keep the resume link on
this phase and record the exact next action. Leave later phases pending.

## Handoff to phase 10

Open and edit [phase 10](phase-10.md) before marking this phase done.
Verify its paths, symbols, assumptions and tests against the current tree.
Repair stale instructions in place and replace its incoming handoff even
if the rest still fits. Pass phase 10 the reconciled test manifest, collection differences, remaining exceptions and any stale references to recheck.

Record the prompt edits and final checkpoint in [progress.md](../progress.md).
Mark phase 9 done and phase 10 ready, move the resume link to phase 10,
and stop. Do not start the successor in this thread.
