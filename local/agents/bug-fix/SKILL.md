---
name: bug-fix
description: Fix the verified findings of a bug-hunt run, with a test for each and a resumable tracker. Use when asked to fix, continue or resume fixing a run in the local hunts folder of a project. Not for finding bugs, or for fixing a single bug the user describes.
---

# Bug fix

Fix the findings of a finished hunt and prove each fix. Do not hunt for new
problems.

**Command:** `bug-fix <run-dir> [--only <severity or IDs>]`
**Resume:** run the same command again

You are the main agent. You plan, track, merge and report. Fresh agents fix and
check.

## Inputs

| Path in the run folder | Use |
|---|---|
| `findings.md` | What to fix, in what order, and the owner's answers |
| `modules/*.md` | Evidence, fix and test for each finding |
| `patches/*.patch` | Proposed fixes, if present |
| `fixes.md` | Your tracker. Only you write it |

Stop if `findings.md` is missing. In older reports, `Correction` and
`Final severity` override `Fix` and `Severity`.

## 1. Plan
1. If `fixes.md` exists, follow **Resume**.
2. Read the project instructions and `findings.md`.
3. Check for code changed since the reviewed commit, and for proposals that
   touch the same code. Mark overlapping findings `decision`.
4. Create a work branch. Run the tests on each supported Python version, the
   type checks and the linters. Record commands and results. Stop if they
   can't run.
5. Create `fixes.md` from `assets/fixes.md`, with a row for every finding.
6. Set the rows:
   - A decision the owner answered is `todo`, using that answer.
   - An unanswered decision is `decision`.
   - A rejected, duplicate or covered finding is `closed`.
   - A finding outside `--only` is `deferred`.
   - **Minor** and **Unproven** entries get no row and are not fixed.
7. Batch the `todo` rows by the files they change, about three to eight each.
   Follow the phase order in `findings.md`, or else severity and dependencies.
8. Run `python <skill-dir>/scripts/check_fixes.py <run-dir>` and clear what it
   reports.

## 2. Fix each batch
- One fresh agent per batch, given `references/fixing.md`, its findings, their
  files and the absolute run folder path. Use the lowest model tier that fits.
- At most three at once, each in its own worktree on branch `fix/batch-NN`,
  and only if they share no source or test files and have no dependency.

## 3. Check each batch
A fresh agent that did not write the fixes follows `references/checking.md`.
Send failures back once. If they fail again, undo them and mark them `blocked`.

## 4. Merge
Merge one checked batch at a time and run the full tests. If it breaks them and
you can't repair it, undo the merge and mark its rows `blocked`. Stop the run
only if undoing it does not restore the tests.

## Saving progress
The run can stop at any moment. Update `fixes.md` before a batch starts and
whenever its status changes: `todo`, `fixing`, `checking`, `merged`.

## Resume
1. Compare `fixes.md` with the branches and commits. Trust the commits.
2. `fixing`: keep committed findings, discard uncommitted changes in that
   worktree, and continue with the rest.
3. `checking`: check the batch again from the start.
4. `merged`: skip it.

## Finish
1. Run every baseline check again, and `check_fixes.py`.
2. No row may be left `todo`.
3. Report: counts by status; fixes that differ from the reports; blocked and
   stale findings with reasons; new problems; results against the baseline;
   decisions for the owner, each with a recommended default.

Do not push, or merge the work branch into main.