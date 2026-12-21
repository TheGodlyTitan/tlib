---
name: better-planning
description: >
  Orders agreed work into items, dependencies and evidence gates, and tracks
  which step may proceed. Use when asked to plan or stage a migration, rollout
  or multi-phase change, sequence dependent work, decide what can continue
  while something is blocked, or judge whether a phase gate is really
  satisfied. Not for a single reversible edit, or for clarifying an outcome
  that is not agreed yet.
metadata:
  version: "1.0.0"
---

# Better Planning

Keep one plan that shows what is done, what is blocked, and what evidence each
gate still needs. A finished subtask never opens a gate on its own.

## Choose the weight

- **No plan:** one step, or a few with no real dependency.
- **Short plan:** a checklist that names the dependencies and any gate. Use the
  project's tracker or the conversation.
- **Structured plan:** several phases, or gates that must survive a handoff. Use
  the format in `references/shared-formats.md` and the checker below.

Use one authoritative plan. If a native tracker can hold dependencies and
evidence, that tracker is the plan.

## Workflow

### 1. Break the work down (Agent)

- Read the objective, criteria, decisions, constraints and any existing plan.
- Define items by a tangible deliverable.
- Add a dependency only when the prerequisite can change whether the next step
  is safe or possible. Preference is not a dependency.
- Assign every accepted decision that implies work to an item.
- Model a required approval as an item. It is done when its `decision_ref` names
  the decision.
- Include integration as its own item when separate results must be combined.

### 2. Place gates (Agent)

Put a gate where a risk-bearing step depends on evidence, not between every
pair of steps. Tie it to adopted criterion IDs, its prerequisite items, and the
scope the check must cover. Fill in its target when the candidate exists.

### 3. Keep it true (Acting agent)

- Update status from what you observed, not from what was attempted.
- Before relying on a gate, observe the target again.
- Pass a gate only when the result has the gate's scope, the exact live target,
  and a `pass` for **every** criterion the gate lists, including any the wider
  result calls advisory. A worker's local pass does not satisfy an integration
  gate.
- Missing, stale or failing evidence keeps the gate blocked. Say what is
  missing, and continue with unrelated ready items.
- If the target moved, reopen the gate. Read `references/replanning.md` then, and
  also when a prerequisite fails, the scope changes, or a resumed run disagrees
  with the plan.
- Mark cancelled work `dropped` with its decision. Dropped work satisfies no
  prerequisite, so revise what depended on it.
- Raise the revision on every edit.

### 4. Check a structured plan (Code)

Run at adoption and after a material revision:

`python <skill-dir>/scripts/check_plan.py PLAN`

It prints `findings` and `ready`, the pending items whose prerequisites are met.
Exit 0 is a valid plan, 1 is invalid content, and 2 means it could not read the
file. It does not open result references, so compare each gate's result yourself.
If Python 3.11+ is unavailable, check the same rules by hand.

### 5. Close (Acting agent)

Close when every item is done or dropped and every gate has passed, or when the
owner records another disposition in `closure_ref`. Keep the evidence that the
plan cites.

## Boundaries

- The owner sets scope and approves material changes. Only the owner can waive a
  gate, and a waived gate is never marked passed.
- Planning does not grant permission to delegate, push or deploy.
