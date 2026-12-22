---
name: better-recovery
description: >
  Resumes a stopped agent run safely, and prepares a run so someone else can
  resume it. Use when asked to resume, continue or pick up interrupted work,
  when a connection or session dropped and it is unclear whether an action took
  effect, when preparing a handoff, or before an import, deploy, payment or
  other action that would be unsafe to repeat if its response were lost. Not
  for routine progress tracking or agents that are still running.
metadata:
  version: "1.0.0"
---

# Better Recovery

A checkpoint says where to look. Live evidence says what happened. Never
repeat a consequential action because a record lacks its result.

This workflow assumes the old run has stopped and there is one successor. If
another run may still be acting, pause the affected work and settle that first.

## Before an action that is unsafe to repeat (Agent)

1. Save a checkpoint before acting. Record the operation as `unknown`, with the
   correlation ID or query that can later reveal its outcome.
2. Put the checkpoint's absolute path, `project_id` and `task_id` on a durable
   task surface the successor can open.
3. Act, then update the operation from what you observe.

Skip this for short, reversible edits.

## At a planned handoff (Agent)

Refresh the checkpoint with the current partial work, unresolved operations,
blockers and the next permitted action. Read it back. Confirm the successor can
open every essential reference, and disclose any that it cannot. Only then
share its location.

## Resuming (Agent)

### 1. Establish the state

- Confirm the old run stopped, from a completion signal or the owner. Elapsed
  time proves nothing.
- Confirm the project and task match.
- Inspect live files, repository state and services before trusting any record.
  Check for work in other worktrees and uncommitted changes.
- Preserve partial work before changing anything.
- Without a usable checkpoint, reconstruct only what evidence supports. Block
  any action whose identity, authority or evidence is missing.

### 2. Reconcile each unresolved operation

| Outcome | Then |
|---|---|
| Applied, with evidence | Record the evidence. Do not repeat it. |
| Unapplied, with evidence | Proceed if authorized and the earlier attempt can no longer complete. |
| Unknown | Stay blocked. Read `references/uncertain-actions.md`. |

### 3. Continue from the plan

- Update the authoritative plan from what you observed. If the plan and the
  checkpoint disagree, live evidence decides. Do not copy plan status into the
  checkpoint.
- Request a verdict only where the next step needs one, on the live target.
  Earlier results are prior evidence, kept with their original target. Formats
  are in `references/shared-formats.md`.
- Save the reconciled checkpoint, then continue or return one specific blocker.

## Checkpoint helper (Code)

- `python <skill-dir>/scripts/checkpoint.py read PATH`
- `python <skill-dir>/scripts/checkpoint.py save PATH INPUT`

```json
{
  "schema_version": 1,
  "project_id": "catalog",
  "task_id": "csv-migration",
  "requirement_refs": ["issues/42.md#criteria"],
  "plan_ref": "issues/42.md#plan",
  "artifact_refs": ["worktree: ../catalog-csv"],
  "operations": [{
    "id": "import-1",
    "description": "Submit the staging import",
    "target": "staging",
    "status": "unknown",
    "query_ref": "correlation csv-7781"
  }],
  "resume_note": "Query the import by its correlation ID before anything else."
}
```

`run_ref` and `verification_refs` are also optional. An operation is `unknown`,
`applied` or `unapplied`. The last two need `evidence_ref`. Optional fields are
`query_ref`, `idempotency_ref`, `prior_attempt_id` and `disposition_ref`.

The report has `status`, `checkpoint` and `error`:

| Exit | Status | Meaning |
|---|---|---|
| 0 | `ok` | Read, or saved and read back. |
| 1 | `invalid` | No checkpoint there, or bad content. A corrupt file is never overwritten, so save to a new path and update the recorded location. |
| 2 | `unavailable` | The storage or input cannot be used. |
| 3 | `conflict` | The save would change the checkpoint's project or task. |

If a save's outcome is unclear, read before retrying. Use a local filesystem,
because the save relies on atomic replacement. Keep credentials and raw logs
out. If the helper cannot run, put the same fields in an authorized handoff note
and disclose that limit.

## Closing

Close once nothing needs resuming. Save with `resume_note` set to `null`. Every
operation still `unknown` then needs a `disposition_ref` citing the owner's
decision. Delete a checkpoint only under the task's retention policy or with the
owner's authorization.
