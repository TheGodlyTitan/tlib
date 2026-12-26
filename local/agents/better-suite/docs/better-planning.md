# Better Planning

Better Planning turns a settled objective into ordered work, evidence gates, and a visible record of progress. Load it when steps have meaningful dependencies or a gate must hold across several phases. It prevents an agent from advancing on a completed subtask while prerequisite work or evidence is still outstanding.

## Why build it

A compatibility migration can finish changing readers before the staging import runs and still look nearly complete in a flat checklist. Advancing to removal at that point can break consumers or recovery. A dependency and a named gate make that missing step visible. The workspace’s `agent-orchestration` skill handles worker dependencies. This design leaves dispatch there during migration and covers task-level dependencies and phase progression. The build needs one workflow, one reference, and a small checker. Maintain fixtures for blocked gates and changing plans. Native trackers and a short checklist are sufficient when there is no significant sequencing or evidence risk.

## Scope and invocation

Own the plan’s work items, prerequisites, milestones and gates, status vocabulary, and progression rules. This includes the former workflow proposal. Use one plan even when a native tracker displays it. The acting agent applies the rules and carries out the work. The owner or existing authority sets scope and approves consequential changes. Delegation, repository mutations, verification verdicts, and durable recovery remain separate jobs. Load for “stage this migration,” “plan implementation after the API change,” or “what can proceed while staging is blocked?” Skip it for one reversible edit or a request to clarify an outcome before there is enough agreement to sequence affected work.

## Workflow and deliverables

1. **Agent** reads the objective, source criteria and decisions, constraints, and any existing plan. Group work by tangible output. Use dependencies only when a prerequisite can change whether the next step is safe or possible. Model a required approval as an item with an authoritative decision reference. Cluster independent work so it can proceed sequentially or in parallel as permitted.
2. **Agent** identifies gates where a material next step depends on evidence. Use the [active plan and verification formats](../MAP.md#shared-formats). Tie each gate to adopted criteria, prerequisite items, and the intended check scope. Resolve the gate’s target when the candidate exists. Take criteria from the owner request or authoritative project source if an alignment workflow is unavailable. Record the plan in the task’s existing artifact or native tracker. A short plan can express the same semantics in prose.
3. **Acting agent** updates status from observed starts, blockers, and results. Re-observe the target before relying on a gate. If it changed, get a result bound to the new target, reusing old observations only when justified. Reopen an invalidated gate, clear current bindings, retain the old transition, block and notify active dependents, and reassess completed work. Mark canceled items `dropped` with the decision reference and revise dependencies.
4. **Acting agent** compares the result’s scope and exact live target and requires a pass for every gate criterion, including one advisory in a broader result. Missing, stale, or nonpassing evidence keeps the gate blocked. If the owner expressly waives a gate, retire it in the revised plan, preserve the prior result in history, and replace that prerequisite with a decision-backed approval item. Never mark a waived gate passed. Close under the [saved-state rule](../MAP.md#saved-state).

The [map](../MAP.md#relationships) owns optional exchanges. Follow its [saved-state rules](../MAP.md#saved-state). Write the plan at creation and update it when progress or scope changes. Keep item and gate status in that one record and link to external evidence. On resumption, use live evidence to correct plan status. Close the plan when the task ends and archive or delete it only under task retention policy or owner authorization. Standalone, use the task’s existing tracker, project file, or conversation as the authoritative plan and run applicable checks directly.

## Components

The future `SKILL.md` carries the workflow, status transitions, and rules for a light versus structured plan. Load `references/replanning.md` when a prerequisite fails, accepted scope changes, or a resumed run disagrees with the plan. Cover transitive invalidation, keeping historical outputs, and what can continue independently.

Use `scripts/check_plan.py PLAN` at adoption or material revision. Python 3.11+ standard library reads UTF-8 JSON and returns `findings` by field and ID, plus `ready` (pending items with declared prerequisites met, empty on errors). Check the shared shape, unique IDs, references, states, cycles, prerequisites for active or done items and passed gates, and required decision, note, target, and result fields. Check optional `history` against the shared field and state rules, with event revisions no higher than the plan revision. The agent checks adoption, compares result contents, and confirms live applicability. The checker does not open result references or write. Use the [suite CLI convention](../MAP.md#shared-formats) and check manually if unavailable.

## End-to-end example

The owner asks for a CSV migration that preserves JSON compatibility. The acting agent checks `JSON-1` against the candidate and records its passed gate before attempting the import. Staging is unavailable, so the agent opens `replanning.md`, records the blocker, and takes an independent ready documentation item. Before retrying, it finds the candidate changed and reopens `json-gate` with a note that the candidate needs a fresh result. In revision 4 it clears the current binding and records the transition in `history` with `revision: 4`, `id: json-gate`, `from: passed`, `to: blocked`, and the old values in `prior_target` and `prior_result_ref`. It requests a result on the new target and applies it only after every gate criterion passes. Once the service is available, it records the import and checks `CSV-1` on the live batch. The checker validates the declared plan and the acting agent compares the result and closes the migration.

## Success criteria

- Detect bad dependencies and premature states. List unrelated ready items when another branch is blocked. Compare premature transitions and planning effort with the native plan alone.
- A stale or worker-local pass cannot advance an integration gate. A reopened gate blocks active dependents and retains earlier evidence only as history. Test a valid history event, an invalid revision or state, and a retired gate with a null `to`. A waiver is traceable to the approval item, and dropped work cannot satisfy a prerequisite.
- An explicit one-step request skips the structured plan and checker. Claude and Codex can each apply the workflow from ordinary task notes without a native tracker.

## Owner decisions

- **What needs a gate?** Require gates for risk-bearing phase transitions or named acceptance checks. Use ordinary item prerequisites for routine sequencing.
- **Where should the plan live?** Prefer the existing project or host task surface when it can carry the dependencies and evidence. Use one task-scoped artifact when it cannot.
