# Delegation

## Slicing

- Split a read-only sweep by area, not by question. Two workers asking different
  questions of the same files both pay to read them.
- Split writing work where the files, interfaces and checks separate. If one
  slice changes an interface that another uses, they are sequential.
- Keep an assignment whole when its parts can only be checked together.
- Split mechanical work out of a judgment task so it can use a lower tier.

## The brief

The worker has no history. Everything it needs is in the brief or at a path the
brief names.

| Field | Content |
|---|---|
| Identity | Assignment, task and parent IDs, and `plan_item_id` if there is one. |
| Objective | One sentence on what is different or known afterwards. |
| Deliverable | One path, change, or exact answer shape. |
| Mode and write scope | Read or write. For writes, the exact paths and shared resources. |
| Exclusions and authority | What it must not touch or decide, and limits it inherits. |
| Context | Paths and sections to open, and prerequisites already accepted. |
| Workspace | Location and full baseline revision. |
| Acceptance check | The exact command and directory, and what passing looks like. |
| Budget | Estimates, kept separate from limits the host enforces. |
| Escalate when | Blocked, out of scope, at a limit, or facing a reserved decision. |

Steps belong in a brief only where order matters or a step is not obvious.

## Minimum context

- Name the section, not the document. Name the path, do not paste the file.
- Include the one decision or constraint that would change the result, and say
  why it matters.
- Give resolved paths and IDs, never placeholders.
- Confirm the worker can open each source. A path only you can read is missing
  context.
- Leave out the process that produced the task.

Test it: could a fresh reader state the objective, the exclusions, the source of
truth and the shape of the answer from the brief alone?

## The return

| Field | Content |
|---|---|
| Status | `submitted`, `partial` or `blocked`. Only the parent accepts. |
| Assignment ID | As given in the brief. |
| Artifact | Path, revision or answer. |
| Evidence | Command, directory, target and result. Failure excerpts, not full logs. |
| Unchecked | What was not examined or run. |
| Deviations | Anything done differently, and why. |
| Blockers | What stopped it, and what would clear it. |

A worker cannot widen its own authority or approve anything.
