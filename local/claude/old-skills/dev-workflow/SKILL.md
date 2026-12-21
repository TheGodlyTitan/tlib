---
name: dev-workflow
description: >
  The branch-based development workflow: propose, prepare, run phases, and
  final review. Use when asked to propose or design a change to a system
  (upgrade, redesign, refactor), to write, review, check, or correct a
  proposal document, to prepare an approved branch, to run
  or resume the phases of a branch, or to do its final review and report. A
  proposal about a standard, a convention, or agent tooling is answered in
  chat and does not use this skill.
---

# Development Workflow

One implementation or update, one git branch, merged by the owner at the end.
The owner approves direction. Agents do the work and show evidence.

## Size the task first

A small, clear, easily undone change skips this workflow: do it, verify it,
and reply in a few lines. Honor explicit in-scope proposal requests.
When unsure whether a change is small, ask.

## Stages

Load only the reference for the stage you are in.

| Stage            | Read                         | Output                     | Stops for the owner
|------------------|------------------------------|----------------------------|--------------------
| 1. Propose       | `references/proposals.md`    | `proposal.md`              | Yes, for approval
| 2. Prepare       | `references/prepare.md`      | branch, `progress.md`      | No
| 3. Run phases    | `references/run-phases.md`   | code, tests, commits       | No
| 4. Final review  | `references/final-review.md` | `report.md`                | Yes, to merge

- For proposal reviews and checks, return findings only. When asked to
  write or correct a proposal, edit the file and stop for approval.
- Approval starts stages 2 to 4. Resume an approved run via stage 3.
  An explicit stage limit always wins, including "prepare only".
- Resolve `<skill>` to the directory containing this SKILL.md. Resolve
  project paths from the repository root. The orchestrator dispatches
  subagents directly from the roadmap and tracks state in progress.

## Stage resources

- Proposal sections use `references/evaluating.md`, `references/designing.md`
  and `references/roadmap.md`. Validate with `scripts/check_proposal.py`.
- Prepare with `assets/progress-template.md`. Dispatch uses the tier table
  in `references/roadmap.md`.
- Review uses `assets/report-template.md` and `scripts/verify_report.py`.
- When maintaining the skill, run `scripts/test_checkers.py`.

## Branch files

`.local/branches/<branch>/`, where `/` becomes `-`.
Before writing, match the exact branch against existing records. If names
collide, use a distinct folder and record its mapping. Ask if ownership
is unclear. Treat records as potentially tracked and avoid sensitive data.

| File          | Holds                              | Written by
|---------------|------------------------------------|-----------
| `notes.md`    | The owner's ideas                  | Owner
| `proposal.md` | Approval summary and roadmap       | Proposal author
| `evidence.md` | Optional supporting research       | Proposal author
| `progress.md` | Current state and evidence         | Orchestrator
| `report.md`   | Final outcome                      | Review agent

Each fact has one home. Files carry context between agents, not chat history.

## Rules for every stage

- No code is written before the branch exists.
- Report a check as passing only if it was run.
- When documentation feeds schemas or tool calls, apply the
  docstring-writing skill's Generated descriptions rule. Record the
  original and candidate snapshots, approved differences and exceptions
  in progress. Require independent comparison again at final review.
- Stop and ask the owner if an assumption proves false, if the goal, scope,
  or "Done when" would change, or if an action is destructive or hard to undo.
- A subagent cannot decide those. It returns `blocked` to the orchestrator.
- A scope change goes into `proposal.md` and needs the owner's approval.
