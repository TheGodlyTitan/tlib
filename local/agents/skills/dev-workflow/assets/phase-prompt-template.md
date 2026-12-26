# Phase <n>: <name>

Branch: `<branch>` at `<starting commit>`

## Objective
<What is different when this phase is done.>

## Scope
- Touches: <files and shared resources>
- Not in this phase: <exclusions>

## Read first
- `<path>`: <why>

## Tasks
1. Confirm the branch and starting commit. <task>
2. Run all gates. Commit only this phase's changes after all gates pass.
   If any gate fails, return blocked with the failure output and diff.
   Never commit when blocked.

## Gates
- `<command>`: <expected result>

## Stop and return `blocked` if
An assumption proves false, the goal, scope or "Done when" would change,
or an action is destructive or hard to undo. Return the decision to the
orchestrator, who pauses the run and asks the owner.

## Return
- Status: <complete | blocked>
- Checks: <command → result>
- Deviations: <what and why, or None>
- Open items: <items, or None>
- Affects later phases: <effect, or None>
- Commit: <hash, or None when blocked>