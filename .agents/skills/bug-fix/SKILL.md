---
name: bug-fix
description: >
  Fix selected project issues, plan a batch or recover a paused fix run from issue reports, hunt findings or a legacy findings.md. Use for applying, checking or resuming verified fixes. Excludes new bug sweeps, diff review and debugging an isolated failure without an issue record.
metadata:
  version: "3.1.0"
---

# Bug fix

Run or resume `bug-fix <project> [--only <IDs or severities>] [--agents <n>]`.
Accept a report, hunt file or registry path to identify the project and
selection. Default to four concurrent agents at most. Resolve historical
references by project, hunt and `known_as`. Check the evidence when names
overlap. Leave legacy trackers untouched.

Read `references/project-fix.md` and the shared
`.agents/skills/bug-hunt/references/registry.md`. Run
`python .agents/skills/bug-hunt/scripts/issues.py PROJECT plan` from the
integration checkout. Add `--hunt HUNT-NNN` or `--only ID,ID` for a subset.

## Coordinate the fix run

1. Inspect existing worktrees, handoffs and commits first. Use a separate
   integration worktree. Resume the existing branch when available.
   Inspect each selected report with `show`. Record the initial selection
   and unanswered questions. Ask the owner for decisions together.
   Check the baseline and prove a deliberate failure in an isolated copy
   is caught by its tests. Stop if the tests read the wrong copy.
2. Propose a model and reason per batch for owner approval before dispatch.
   Preserve the approved choices on resume. Use a separate worktree per
   batch. Run disjoint lanes in parallel and each lane's batches in order.
   Send existing candidates directly to the remaining check or repair.
3. Give fixers `references/fixing.md` and fresh independent checkers
   `references/checking.md`. Supply the project, report paths, IDs,
   branch, baseline and the absolute CLI path. Only the coordinator writes
   reports. File discoveries separately and retain the captured selection.
4. Merge checked batches one at a time on the integration branch. Require
   the full baseline and confirm each change survives before marking it
   fixed. Commit the updated reports, hunt handoff and regenerated lists
   together. Then run `issues.py PROJECT prune` to delete the closed
   reports and commit that separately. Run `issues.py PROJECT check` and
   compare the remaining plan with the handoff after interruption.
5. Report results against baseline, changed scope, discoveries, holds,
   pending decisions and the branch to review. Preserve unfinished work.
   Never push or merge into the owner's branch.
