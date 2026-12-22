---
name: better-alignment
description: >
  Settles what the owner wants before consequential work starts, and records it
  as outcome, constraints and acceptance criteria. Use when a request could
  mean two materially different things, requirements or instructions conflict,
  scope is unclear in a way that affects a public contract, data, cost or
  permissions, when asked to define success or acceptance criteria, or when a
  new instruction changes work already agreed. Not for choosing how to
  implement an agreed outcome.
metadata:
  version: "1.0.0"
---

# Better Alignment

Keep material choices with the owner and let everything else move. Ask only
when the answer changes what gets built.

## When to skip

A clear request with reversible implementation choices needs no questions.
Proceed, and mention an assumption if the reader would want to know it.

## Workflow

### 1. Read before asking (Agent)

Check earlier owner decisions in the task, then the smallest project source
that could settle the question. Sort what you find into settled requirements,
interpretations the evidence supports, and reversible choices that are yours.

### 2. Apply the materiality test (Agent)

Ask when more than one interpretation is plausible **and** the difference
changes at least one of:

- scope, or work the owner would not expect
- public behavior or a contract someone else consumes
- permissions or access
- cost
- an irreversible effect
- what would count as acceptable

Otherwise choose, and state the assumption where it matters.

When you ask:

- Lead with the question that unblocks the most work. Group independent
  questions into one round.
- Give the concrete consequence of each answer, and recommend one when the
  evidence supports it.
- Continue read-only work and work that holds under every answer. Pause only
  what depends on the decision.

Read `references/material-decisions.md` when instructions conflict or the
request changes midway.

### 3. Take the decision (Owner)

- Silence leaves the choice pending.
- A partial answer settles only its own part.
- "You decide" is a delegation. Record it and stay inside its scope.
- An irreversible effect needs explicit approval where approval is required.

### 4. Record and hand off (Agent)

Return the agreed outcome, the assumptions, and the decisions still open.

- Give each adopted criterion a stable, readable ID such as `CSV-1`, one
  observable result, the conditions it holds under, and what would fail it.
- Keep proposed criteria marked as proposed until the owner adopts them.
- A changed meaning gets a new ID. Never reword an ID that a verdict cites.
- Before consequential work relies on an inline decision, or before a handoff
  or context loss, put it on a task surface the next agent can open.

Keep the agreement inline by default. Use an existing issue or design document
when several people or sessions need it.

If another agent will verify the work, use the request format in
`references/shared-formats.md`. `criteria` carries the adopted IDs and sources.
Bind `target` only once the deliverable exists.

## Boundaries

- Project instructions stay authoritative for project policy. If the request
  conflicts with one, name the source and ask for an exception only from
  someone entitled to grant it.
- Do not emit a completion verdict. If a verdict exposes an ambiguous
  criterion, settle the criterion before asking for another check.
