---
name: agent-orchestration
description: >
  Delegating work to subagents: whether to delegate at all, which model tier
  to use, what the brief and the return must contain, which tasks may run in
  parallel, and how to verify a result before accepting it. Use when
  considering spawning an agent or subagent, fanning out a search, audit or
  review, choosing a model tier for a task, writing instructions another
  agent will execute, or judging whether delegation is worth its cost.
metadata:
  version: "1.0.0"
---

# Agent Orchestration

Delegation must reduce total work, not distribute it. A subagent starts
cold: it re-reads everything it needs. Delegation pays only when that
re-reading is cheaper than the alternative, or when nothing else buys the
same thing.

## Decide first

Delegate when at least one holds:

| Reason           | Condition
|------------------|----------
| **Reading cost** | The task reads far more than its brief and its answer: a sweep over many files, an audit, a wide search.
| **Parallelism**  | It is independent of your current work and can run at the same time.
| **Context hygiene** | Its intermediate output — logs, dumps, whole files — would crowd out context you still need.
| **Fresh judgment** | The verdict must not be anchored by your own reasoning. Independent review is the one case that costs more and is still right.

Do not delegate when any holds:

- You have already read the context it needs. Handing it over pays twice.
- The brief would be longer than the work.
- It depends on a decision you have not made yet.
- It is a short edit to files already in front of you.
- Its result cannot be checked. No verifiable deliverable, no delegation.

State the reason in one line when you delegate. If you cannot name one,
do the work yourself.

If delegation is unavailable, say so as a blocker and keep enough state
that the work resumes without repeating anything.

## Tier

Pick the lowest sufficient tier and give a one-line reason.

| Tier     | Handles
|----------|--------
| **Low**  | Explicit mechanical changes whose correctness a script or exact command decides.
| **Mid**  | Judgment inside a clear boundary: the goal is fixed, the path has a few choices.
| **High** | Ambiguity, design, or cross-cutting decisions with no stated boundary.

| Tool        | Low        | Mid         | High
|-------------|------------|-------------|------
| Claude Code | haiku      | sonnet      | opus
| Codex       | gpt-6-luna | gpt-6.2-sol | gpt-6.3-astra

Use the available equivalent within the chosen tier; record missing
capacity as a blocker. Split mechanical work out of a judgment task so it
drops a tier. Never vary tiers for variety. Only a failed check permits
raising a tier.

## Brief, return, verify

Write the brief from `assets/brief-template.md`. The contract for both
directions is `references/briefs.md`. Two rules carry the rest:

- **One named deliverable.** A path, a diff, or a stated answer shape.
  Not "look into X".
- **One check you can run.** Every brief names the command or comparison
  that decides whether the return is acceptable. Re-run it on anything
  that writes; trust a recorded result only when scope, commit and
  environment match what you would run.

Treat a return as a report, not a fact. "Done, tests pass" with no output
is an unverified claim.

## Parallel work

Read-only fan-out — searches, audits, independent reviews — is safe to run
together and needs no isolation. Writing agents need isolation, a
concurrency cap, and merge ordering: `references/parallel.md`.

## Orchestrator rules

- The orchestrator does not write the feature code it dispatched. Verifying
  and integrating is the job.
- Give each agent the minimum: the task, the paths, the boundaries, the
  check. Never inherited conversation history.
- Findings, state and progress are recorded in one place, by the
  orchestrator only.
