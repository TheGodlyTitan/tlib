# Project fix

## Standards

Use the shared commands and contract in
`.agents/skills/bug-hunt/references/registry.md`. The coordinator owns report
updates. Require independent checks, a surviving integrated change and its
baseline before fixed. Never push or merge to the owner's branch.

## Run

1. Resolve the project and requested IDs, severity or hunt. Inspect worktrees,
   Git history, candidate commits and the recorded handoff before planning.
   Confirm the target checkout and affected files are clean. Work on an
   isolated integration branch, reusing the existing one on resume.
   Use plan and show. Capture the selected IDs in the run handoff or fix
   branch commit message. Replan using those IDs on resume. Ask outstanding
   questions together, recording only owner answers. Surface blocked
   prerequisites and owner decisions. Check the current isolated baseline.
2. Assign non-overlapping lanes to separate worktrees. Record model,
   branch, actual file set and progress in Lanes for a hunt. For a standalone
   run record the handoff in Git and append the check result to Verified.
   Coordinate edits to the same test. Replan on file scope changes.
   Confirm landed work before reconciling a missed report update.
   Send existing candidates to the next unfinished check. Return failed
   checks for repair. Keep exhausted attempts blocked.
3. Each fixer confirms the cause and adds a failing regression test before
   fixing, or proves the equivalent doc, test, simplification or performance
   check. Compare before and after for existing callers, twins and relevant
   dependency versions. Respect the owner's answer. Commit each issue with
   project and ID. A fresh checker removes the change in scratch to confirm
   the regression test fails, reruns evidence and checks the full batch.
   Return a failed check once for repair and retain the failed attempts.
4. Integrate checked batches serially and run the baseline after each.
   Record surviving full commit IDs and the independent check with set,
   regenerate and check the lists, then commit the report changes. Prune the
   closed reports in a second commit, so git keeps each final version.
   Preserve handoff notes about incomplete work. Report the branch, results
   and remaining checks. Stop when the captured selection is accounted for.
5. When fixing or checking exposes a new issue, prove it, return a separate
   draft with the originating ID and publish it with add. Arrange independent
   verification through the project hunt workflow. Keep it outside this
   run's captured selection unless the owner explicitly expands scope.
