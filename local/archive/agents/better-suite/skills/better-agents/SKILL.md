---
name: better-agents
description: >
  Decides whether to delegate work to subagents, writes the brief, checks that
  workers can run together safely, and accepts or corrects what they return.
  Use when considering spawning an agent or subagent, parallelizing work,
  fanning out a search, audit or independent review, choosing a model tier for
  a worker, writing instructions another agent will execute, or handling a
  worker's result or failure.
metadata:
  version: "1.0.0"
---

# Better Agents

Delegation must reduce total work or buy independence. A worker starts cold and
rereads everything, so the default is to do the work directly. The parent stays
accountable for every result.

Delegate only where the host, the owner and the task allow it. Workers do not
delegate further unless that is explicitly authorized.

## 1. Decide (Parent)

Delegate when you can name one reason in a line:

| Reason | Holds when |
|---|---|
| Reading cost | The task reads far more than its brief and answer contain. |
| Parallelism | It is independent of your current work and can run beside it. |
| Context | Its intermediate output would crowd out what you still need. |
| Independence | The judgment must not be anchored by your reasoning. |

Do it yourself when you already hold the context, the brief would outgrow the
work, it depends on a decision not yet made, or you could not check the result.

If delegation is unavailable, work directly or serially. If independence itself
was required, report that as a blocker. Do not review your own work and call it
independent.

Use the least capable tier the host offers that fits the assignment:

- **Low:** a script or exact command decides whether the change is correct.
- **Middle:** the goal is fixed and the path has a few choices.
- **High:** the work is ambiguous, or its decisions cross boundaries.

Raise the tier only after a failed check, and record why.

## 2. Brief (Parent)

Read `references/delegation.md`, which holds the brief and return fields. Two
rules carry the rest:

- One assignment has one named deliverable and one check you can run.
- Pass the smallest set of sources the worker can open, never the conversation.

Confirm that the worker's final workspace actually contains every accepted
prerequisite. An accepted change can still be missing from its baseline.

## 3. Check readiness (Parent and Code)

Read-only workers can run together freely. Before dispatching a writer, or
anything beside an active or proposed writer, run:

`python <skill-dir>/scripts/check_dispatch.py ASSIGNMENTS`

```json
{
  "max_parallel": 4,
  "max_writers": 3,
  "ready": ["parser"],
  "assignments": [
    {"id": "parser", "mode": "write", "requires": [], "state": "pending",
     "writes": ["src/parser"], "resources": ["test-db"], "reserved": false},
    {"id": "parent", "mode": "write", "requires": [], "state": "active",
     "writes": ["docs"], "resources": [], "reserved": true}
  ]
}
```

- States are `pending`, `active`, `submitted`, `accepted` and `blocked`. Keep
  `active` while it is unclear whether a worker stopped.
- Declare generated outputs, lockfiles, ports, caches and databases as paths or
  resources. Paths are relative to the project root and use `/`.
- Use `parent` for your own edits beside workers. It needs a reservation and
  takes no worker slot.
- Use the project's writer cap for `max_writers`. Without one, use 3.

Exit 0 means the `ready` assignments may start. Exit 1 is invalid content. Exit
2 is unreadable input. Exit 3 means valid assignments conflict with the current
state, so wait, narrow or serialize. The check compares declared text only.
Aliases, indirect writes and access remain yours to check. Without Python 3.11+,
apply the same rules by hand.

Give each parallel writer its own workspace on a recorded baseline. Serialize
work you cannot isolate or attribute. Set the worker to `active` and reserved
only after the host shows that it started.

## 4. Coordinate and accept (Parent)

Read `references/coordination.md` with several workers, when a live assignment
changes, and before acting on a return.

- Treat a return as a report. "Done, tests pass" without output is unverified.
- Accept only after comparing the artifact with the brief's scope, target and
  criteria. Work outside the boundary is rejected even when correct.
- Set the correction limit before the first retry. The default is one, carried
  across resumes.
- At a worker's authorized limit, pause, narrow or stop. Extend only with
  approval.
- Acceptance covers one assignment. Check the combined work separately.

Keep assignment state in one place, written only by the parent. If another agent
will verify results, use the formats in `references/shared-formats.md`.
