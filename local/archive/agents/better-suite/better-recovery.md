# Better Recovery

## Overview

A project- and programming-language-agnostic skill that preserves durable execution state, recovers interrupted agent work, reconstructs the current state of incomplete tasks, and supports safe resumption across sessions.

A task should not depend on a single agent session, context window, or subagent remaining active. An authorized agent should be able to identify an interrupted task, determine what has actually been completed, preserve existing work, and continue from a verified recovery point without unnecessarily repeating work.

Better Recovery owns durable execution state and the recovery process. It does not own learned knowledge, requirements, implementation plans, normal workflow sequencing, or the underlying operations performed by specialized skills.

## Design Principles

- **Task identity is persistent:** Associate recovery records with a stable task ID supplied by the task or execution system, independently of session IDs, branches, or worktree names.
- **Checkpoint meaningful progress:** Persist state at material execution boundaries and before planned handoffs or consequential operations where supported.
- **Evidence over recorded progress:** A checkpoint records what was known at a point in time. Reconcile it with live authoritative state before continuing.
- **Preserve work by default:** Do not discard uncommitted changes, incomplete artifacts, or subagent results simply because a session ended.
- **Safe retry:** Do not repeat an operation with external side effects unless its outcome is known or repetition is demonstrably safe.
- **Single ownership:** Better Recovery maintains recovery records; Better Workflow controls active progression and specialized skills own their operations.
- **Executor separation:** Implement persistence, validation, state inspection, and repeatable reconciliation as reusable scripts. Reserve ambiguity, judgment, and policy decisions for the agent or owner.
- **Minimal context:** Store structured execution references and concise handoffs rather than reproducing entire conversations, codebases, or memory stores.
- **Explicit limitations:** Recovery is possible only to the extent that durable records and authoritative sources survive. Never promise exact restoration of lost context or unpersisted work.

## Directory Structure

The following is a proposed extension to a personal agent environment, not a native Claude Code recovery convention.

```text
~/.claude/
├── skills/
│   └── better-recovery/
│       ├── SKILL.md
│       ├── scripts/
│       │   ├── recovery.py
│       │   ├── store.py
│       │   ├── checkpoint.py
│       │   ├── reconcile.py
│       │   ├── validate.py
│       │   └── tests/
│       └── references/
│           ├── recovery-standard.md
│           ├── state-schema.md
│           ├── checkpoint-workflow.md
│           ├── reconciliation-workflow.md
│           └── handoff-standard.md
└── recovery/
    ├── tasks/
    │   └── <task-id>/
    │       ├── state.yaml
    │       ├── checkpoints/
    │       ├── handoffs/
    │       └── operations/
    └── archive/
```

Separate the portable skill implementation from private execution records. The recovery root must be configurable. Host-specific session inspection or persistence adapters may be added without changing the core recovery workflow.

Better Recovery does not maintain a copy of the Better Memory store, project registry, Git repository, task plan, or subagent assignment database. It records stable identifiers and references to the responsible systems instead.

## Recovery Record

A recovery record is a structured description of a task's last known durable execution state.

### Record Types

| Record | Responsibility |
| --- | --- |
| state.yaml | Current durable recovery record, including the checkpoint reference, task identity, execution status, evidence references, and unresolved operations. |
| checkpoints/ | Immutable snapshots of meaningful execution boundaries. Each snapshot has its own ID and timestamp. |
| handoffs/ | Concise, generated transfer summaries for a new session or agent. References point back to the state and evidence rather than becoming another authoritative progress tracker. |
| operations/ | Durable intent and outcome records for consequential operations whose outcome could become uncertain during interruption. |
| archive/ | Completed or explicitly abandoned task records retained according to owner policy. |

State changes must be atomic or transactionally equivalent. Checkpoints must remain recoverable if updating the current state pointer fails. Recovery records should be append-oriented where history matters; an incomplete write must not corrupt the last valid record.

### Example State

```yaml
schema_version: 1
task_id: task-017
project_id: project-a
revision: 12
status: recoverable
updated_at: "2026-12-19T14:00:00Z"

workflow_ref: task-017/workflow
plan_ref: task-017/plan@v2
requirements_ref: task-017/requirements@v1
checkpoint_ref: checkpoint-008
session_ref: session-031

progress:
  reported_phase: integration
  completed_steps:
    - implement-models
    - implement-service
  next_step: integrate-worker-results
  blockers:
    - owner-decision-003

repositories:
  - project_id: project-a
    state_ref: git-observation-042

workers:
  - assignment_id: worker-002
    result_ref: worker-result-007

verification_refs:
  - verification-worker-002

pending_operations:
  - operation_id: op-009
    outcome: unknown
```

This example illustrates the proposed format. References must resolve through the responsible skill or host adapter. The timestamp and identifiers are illustrative. Better Workflow supplies active progress and the next step; Better Git supplies repository observations; Better Agents supplies worker state; Better Verification supplies evidence. Better Recovery persists a snapshot of those references and reported values without becoming their independent author.

### Required Information

| Field | Purpose |
| --- | --- |
| Schema version | Validate and migrate recovery records. |
| Task and project IDs | Resolve the correct authorized task and environment. |
| Revision and timestamp | Detect stale writes and order state snapshots. |
| Recovery status | Distinguish an active record, recoverable interruption, blocked recovery, or archived task. This is not the task's business or workflow status. |
| Checkpoint reference | Locate the last valid durable execution boundary. |
| Requirements and plan references | Identify approved inputs without duplicating their content. |
| Reported progress | Capture the workflow's most recent reported phase, completed steps, and outstanding work. |
| Artifact, repository, and worker references | Identify outputs that must be inspected or preserved. |
| Pending operation references | Identify side effects whose completion status requires reconciliation. |
| Verification and approval references | Show what has been checked and which decisions or permissions remain outstanding. |

Use only fields relevant to the task. Non-coding work does not require Git metadata. A stable task ID must not assume that the repository exists or that a session ID remains available.

## When to Checkpoint

A checkpoint should record meaningful execution changes, not every message or command.

| Trigger | What to preserve |
| --- | --- |
| Task initiation | Approved task identity, plan and requirements references, initial execution boundary. |
| Material work completed | Current progress, changed artifacts, evidence, and remaining work. |
| Subagent completion | Assignment and deliverable references, reported status, outstanding validation. |
| Before a consequential operation | Intent, operation identifier, required approval, and expected observable outcome. |
| After a consequential operation | Observed outcome, supporting evidence, and any remaining uncertainty. |
| Before planned interruption or handoff | Most recent valid state, preserved work references, blockers, and next steps. |
| After successful reconciliation | Revised checkpoint and references to the verified live state. |

Do not rely on the final checkpoint running when a session crashes or is abruptly terminated. Persist incrementally throughout execution. Automatic hooks, where available, may help record events, but the skill must document which interruption modes it can and cannot cover.

## Skill Workflow

Better Recovery has four primary workflows: checkpointing, preparing for interruption, reconstructing state, and resuming work.

### 1. Checkpointing Execution State

Invoked by Better Workflow at defined material execution boundaries or by a responsible skill reporting progress.

| Step | Executor | Action |
| --- | --- | --- |
| Identify the task | Code | Resolve task ID, project association, permissions, and current recovery revision. |
| Collect execution state | Agent / Code | Obtain current reports and references from Better Workflow and relevant specialized skills. |
| Identify recoverability gaps | Agent | Determine whether unresolved changes, external effects, or missing evidence would prevent safe recovery. |
| Preserve work | Agent / Code | Invoke the responsible skill to preserve work when needed. Better Git owns Git-specific preservation actions. |
| Validate snapshot | Code | Check schema, task identity, references, and expected revision. |
| Write checkpoint | Code | Persist an immutable checkpoint and update the current recovery record safely. |
| Confirm | Code | Read and validate the saved checkpoint and return its identifier. |

Checkpoint creation must not commit, stash, merge, reset, delete, or publish work automatically. Such operations require the corresponding specialized skill and appropriate authorization.

### 2. Preparing for Interruption or Handoff

Invoked before a planned stop, context reset, agent transfer, or other known interruption.

| Step | Executor | Action |
| --- | --- | --- |
| Identify unfinished work | Agent / Code | Obtain active work, pending operations, incomplete deliverables, and worker status from their owners. |
| Establish a safe stopping point | Agent | Coordinate with Better Workflow and Better Agents. Do not assume workers have stopped or completed. |
| Preserve artifacts | Agent / Code | Request preservation through Better Git or the relevant artifact owner. Verify references are accessible and durable where possible. |
| Check uncertain operations | Code / Agent | Inspect available outcome evidence. Mark operations unknown when their effects cannot be established. |
| Persist state | Code | Save the latest valid checkpoint and durable recovery status. |
| Generate handoff | Agent / Code | Produce a concise handoff from the saved state and current evidence. Include blockers, discrepancies, and the next permitted action. |
| Escalate if necessary | Owner | Resolve authorization, irreversible actions, or preservation decisions that cannot be handled safely. |

A handoff is an aid for the next agent, not permission to execute anything described within it. Never claim a handoff is complete if critical work cannot be preserved.

### 3. Reconstructing Execution State

Invoked when a task was interrupted unexpectedly, a checkpoint appears stale, a session is lost, or the owner requests resumption.

| Step | Executor | Action |
| --- | --- | --- |
| Resolve recovery target | Agent / Code | Identify the correct task and authorized project; ask the owner if ambiguous. |
| Acquire recovery ownership | Code | Obtain an exclusive recovery lease or equivalent concurrency protection for the relevant task. Do not take over an active worker without resolving ownership. |
| Load durable records | Code | Validate the current recovery record and locate the newest usable checkpoint. |
| Inspect live state | Code / Agent | Obtain current repository, artifact, worker, operation, approval, and verification information from authoritative systems. |
| Compare records | Code | Report deterministic differences between the saved references and live observations. |
| Reconcile discrepancies | Agent | Determine which work is complete, incomplete, superseded, uncertain, or blocked. Do not infer success from a missing error. |
| Restore as needed | Agent / Code | Request authorized preservation or recovery actions from the responsible skill. Avoid destructive rollback by default. |
| Escalate if blocked | Owner | Resolve incompatible changes, missing evidence for consequential actions, or policy exceptions. |
| Save recovered state | Code | Write a new validated checkpoint, retaining the original history and unresolved items. |

If the latest checkpoint is invalid, inspect the most recent valid one. If none survives, reconstruct only what can be established from live evidence and identify missing information explicitly. Request owner input when safe resumption is impossible.

### 4. Resuming Incomplete Work

Invoked after reconstruction establishes a valid, sufficiently complete recovery state.

| Step | Executor | Action |
| --- | --- | --- |
| Obtain necessary knowledge | Agent | Invoke Better Memory to retrieve relevant task, project, and global knowledge. |
| Assemble context | Agent | Invoke Better Context to select the approved requirements, plan, recovered state, evidence, and applicable memories. |
| Recheck alignment | Agent | Invoke Better Alignment if the owner intent or requirements have changed or remain ambiguous. |
| Review next action | Agent | Identify the next incomplete, authorized step. Invoke Better Planning only if a plan revision is necessary. |
| Verify recovered work | Agent / Code | Invoke Better Verification for checks needed to establish that recovered work is usable and that prior evidence remains applicable. |
| Resume | Agent | Hand the reconciled execution state back to Better Workflow, which coordinates normal execution. |
| Release recovery ownership | Code | Close or transfer the recovery lease using the agreed concurrency policy and record the handoff outcome. |

A recovery verdict establishes that work can continue safely. It is not a task-completion verdict.

## Reconciliation and Safe Retry

Saved progress does not automatically describe live execution state. Compare observations with the checkpoint and classify each relevant discrepancy.

| Observation | Recovery action |
| --- | --- |
| Recorded work exists and matches current evidence | Retain the completion reference. Avoid repeating the work unnecessarily. |
| Work is partially completed or changed since checkpoint | Preserve the existing work; inspect it before determining what remains. |
| A subagent's result exists but was never integrated | Request confirmation from Better Agents and Better Git; do not launch duplicate work. |
| A recorded verification result no longer matches the current artifact | Invoke Better Verification to determine the checks that need to be repeated. |
| External operation outcome is unknown | Query its outcome using authoritative evidence or a supported idempotency mechanism. Do not blindly retry. |
| Work cannot be located or verified | Mark it missing or uncertain. Reconstruct or repeat only after assessing safety and obtaining required approval. |
| An owner approval is outstanding or no longer valid | Preserve the gate and request a decision when required. Recovery does not imply approval. |

For supported consequential operations, persist intent before execution and record the observed result afterward. This journal improves the ability to reconcile interrupted operations; it does not guarantee exactly-once execution. If an external system lacks reliable status or idempotency support, an unknown outcome may require owner intervention.

## Handoff Standard

A handoff should be short, evidence-backed, and usable by an agent without the previous conversation.

Include:

- Task and project identifiers, checkpoint ID, and relevant plan references.
- Intended outcome and current execution phase, with links to authoritative requirements.
- Completed and outstanding work, blockers, and known discrepancies.
- Preserved artifact, repository, and worker references.
- Latest applicable verification evidence and unresolved operation outcomes.
- Pending owner decisions and the next permitted action.

Do not include complete transcripts, secrets, duplicate memory entries, or unchecked assumptions. Store essential references in structured state; generate the human-readable handoff from that state.

## Component Responsibilities

### SKILL.md

Define invocation conditions, recoverability requirements, checkpoint and recovery workflows, collaborator boundaries, authority checks, and completion criteria. Load the applicable references selectively.

### Scripts

| Script | Responsibility |
| --- | --- |
| recovery.py | CLI entry point for reading recovery status, checkpointing, preparing handoffs, inspecting interrupted tasks, and recording recovery results. |
| store.py | Durable state storage, revisions, atomic writes, recovery leases, operation records, and archival. |
| checkpoint.py | Create, validate, and locate immutable checkpoints; generate structured handoff inputs. |
| reconcile.py | Compare checkpoint references and recorded observations with supplied live observations; return discrepancies without making irreversible decisions. |
| validate.py | Check schema, identities, permissions, reference integrity, snapshot ordering, and required fields. |
| scripts/tests/ | Verify deterministic persistence, invalid input handling, interruptions during writes, stale revisions, concurrency conflicts, checkpoint selection, and reconciliation output. |

Scripts must return machine-readable results and distinguish valid, blocked, uncertain, and failed operations. They must not implement Git commands belonging to Better Git, invent missing task state, repeat external side effects, or decide semantic discrepancies without review.

Use a configurable storage root, validated paths, concurrency controls, and declared parser/runtime dependencies. Checkpoint files should not contain credentials or unnecessary sensitive data. Access policies must apply to both records and referenced artifacts.

### References

| Reference | Responsibility |
| --- | --- |
| recovery-standard.md | Recoverability principles, preservation, authorization, safe retry, retention, and escalation. |
| state-schema.md | Recovery record, checkpoint, operation journal, identity, lifecycle, and concurrency contracts. |
| checkpoint-workflow.md | Trigger conditions, collection, validation, persistence, and failure handling. |
| reconciliation-workflow.md | Authoritative state inspection, discrepancy classification, restoration, and resumption gates. |
| handoff-standard.md | Concise handoff structure, required evidence, and scope boundaries. |

## Integration With Better Skills

| Skill | Authoritative responsibility | Interaction with Better Recovery |
| --- | --- | --- |
| Better Alignment | Owner intent, requirements, constraints, and acceptance criteria. | Supplies current approved requirements; resolves ambiguity or changed intent. |
| Better Planning | Work decomposition, dependencies, and implementation plan. | Supplies plan references and revises the plan when needed. |
| Better Workflow | Active orchestration, normal sequencing, and progress decisions. | Supplies reported progress and invokes checkpoints; takes control after recovery. |
| Better Agents | Delegation, worker assignments, and deliverable coordination. | Supplies worker status and result references; resolves interrupted assignments. |
| Better Git | Repository state, branches, worktrees, and Git operations. | Inspects, preserves, and restores repository work through its own authorized workflow. |
| Better Memory | Learned discoveries, decisions, and durable knowledge. | Retrieves relevant knowledge using the same task ID; does not store recovery state. |
| Better Context | Active context selection and budgeting. | Assembles the specific information required for the resumed session. |
| Better Verification | Evidence-backed validation against requirements. | Checks recovered work and determines whether prior verification still applies. |
| Better Retrospection | Analysis of completed execution and improvement proposals. | Consumes recovery events and metrics to identify recurring interruption or rework patterns. |
| Better Writing | Quality of written communication. | Improves handoff and recovery-report prose when needed. |

Better Recovery owns recovery records and the recovery workflow, not the authoritative content or operations that those records reference. Do not make a second task planner, Git manager, memory system, or workflow controller inside the skill.

## Completion Criteria

A recovery operation is complete when:

- The correct authorized task and project are identified.
- A valid durable checkpoint has been loaded or reconstructed.
- Existing work has been preserved to the extent supported by the relevant systems.
- Recorded progress has been reconciled with live authoritative evidence.
- Uncertain external operations, missing artifacts, and outstanding decisions are explicitly identified.
- Necessary verification of recovered work has been performed or its limitations reported.
- The next step is clear, permitted, and transferred to Better Workflow, or the task is explicitly blocked.
- Updated recovery records are valid, durable, and protected from concurrent conflicting updates.

## Implementation Roadmap

1. Define task identity, schema, state ownership, storage location, and collaborator interfaces.
2. Implement revision-safe recovery storage, immutable checkpoints, validation, and deterministic tests.
3. Implement handoff generation, operation journaling, and deliberate interruption handling.
4. Add live-state reconciliation and safe resumption through authorized collaborator interfaces; support Git and non-Git tasks.
5. Evaluate abrupt termination, stale checkpoints, interrupted subagents, concurrent recovery attempts, and uncertain external operations with representative tasks. Add host-specific hooks only where supported and beneficial.

Measure completed recovery scenarios, work lost or unnecessarily repeated, time and tokens required to resume, and incorrect success claims. Compare results against a baseline without the skill.

## Expected Outcome

A reusable recovery capability that allows agents to resume incomplete work across sessions without depending on an intact original conversation. Durable execution records, evidence-based reconciliation, and safe handoffs preserve progress while maintaining clear boundaries between the other Better Skills.
