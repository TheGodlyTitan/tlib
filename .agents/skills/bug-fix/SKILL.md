---
name: bug-fix
description: >
  Fix the verified findings in a bug-hunt findings.md with parallel agents, a
  test for each fix, and an independent check. Use when asked to fix, continue
  or resume the findings of a hunt under local/<project>/hunts. Not for finding
  bugs (bug-hunt does that), or for fixing a single bug the user describes.
metadata:
  version: "1.1.0"
---

# Bug fix

Fix the findings of a finished hunt and prove each fix. Do not look for new
problems.

**Command:** `bug-fix <findings.md> [--only <severities or IDs>] [--agents <n>]`.
At most `n` agents run at once, 4 by default.
**Resume:** the same command. See **Resume**.

`findings.md` is the index and the tracker. Each row links to the module report
that holds the evidence and the proposed fix. Do not keep a second tracker.
Only you, the main agent, change `findings.md`, and only through
`findings.py`. Nobody changes the reports. You do not need to read them:
fix agents and checkers do, one finding at a time.

`findings.py` below is `python .agents/skills/bug-hunt/scripts/findings.py`,
run from the repository root. The bug-hunt skill lists its commands.

## 1. Read

1. Read `findings.md`. If it has a **Before fixing** section, do what it says
   before anything else, or stop and tell the owner why you cannot.
2. If the hunt's folder has uncommitted changes, stop and ask the owner to
   commit them.
3. Work outside the repository folder, never in the owner's checkout:
   `git worktree add -b <run>/fixes <dir>/fixes HEAD`, where `<run>` is the
   name in the file's title. **From here on, `findings.md` means the copy in
   that worktree.**
4. Ask the owner any unanswered questions together, once, with their
   recommended answers. Record the replies with `--answer`. **Never answer for
   the owner.** Unanswered findings are left alone, and the rest go ahead.
5. Run `findings.py plan <findings.md> [--only ...]`. Lanes share no source
   files and can run at the same time. Batches inside a lane run in order. If
   any planned file has uncommitted changes, stop and ask the owner.
6. Run the **Baseline** commands there, then **break the code on purpose and
   confirm the tests fail**: an editable install can silently test the owner's
   copy. Undo it. Stop if the tests cannot run. If results differ from the
   recorded ones, note the new baseline for your report.

## 2. Fix

Start one fresh agent per batch, from as many lanes at once as allowed. Each
gets its own worktree and branch, made from the current `<run>/fixes`:
`<run>/<first ID in the batch>`.

Give it the absolute paths of `references/fixing.md`, `findings.md` and its
worktree, its IDs, the test command that works there, and the `findings.py`
command with the script's absolute path, since a worktree may not hold this
skill. Use the lowest model tier that fits. Do not restate a finding or add your
own rule for it. The report and the owner's `answer` win.

## 3. Check

When a batch is done, a fresh agent that did not write it follows
`references/checking.md`, given the same things. Do not wait for other lanes.
Send failures back to the fix agent once. If a finding fails again, revert all
its commits.

## 4. Merge

Merge one checked batch at a time into `<run>/fixes` with `--no-ff`, and run the
full **Baseline**. Two batches may add tests to one file: keep both additions.
If a merge breaks the baseline and one repair does not help, undo the merge.
Then record every finding in the batch:

| Result | `findings.py set <file> <ID> ...` |
|---|---|
| Merged | `--status fixed --commit "<hash> <hash>"`, every commit of the fix |
| The code no longer has the problem | `--status stale --note <proof>` |
| Failed twice, or broke the merge | `--status blocked --note <why>` |
| The fix turned out to need the owner | `--question "<question> Recommended: <answer>"` |
| The owner said not now | `--status deferred --note <reason>` |

Commit `findings.md` to `<run>/fixes`. Start the lane's next batch only after
this, from the updated branch.

## Resume

1. List the branches `<run>/*` and their worktrees. Use the `findings.md` on
   `<run>/fixes`. **Trust commits over it:** a merged commit names its finding,
   so set any it missed.
2. For each unmerged batch, discard uncommitted changes in its worktree, finish
   its remaining findings, then check and merge it.
3. Run `plan` again for the rest.

## Finish

1. Run every **Baseline** command on `<run>/fixes`.
2. Update the changelog there once, if the project has one. Run the code behind
   each line first.
3. Add new problems with `findings.py unproven`, one line each. First search the
   findings, **Unproven** and the docs: skip repeats, and mark documented limits
   as such. At the end, rerun those that are quick to run and drop any that are
   gone. Commit `findings.md`.
4. Remove the batch worktrees and their merged branches. Keep `<run>/fixes`.

Report counts by status, fixes that differ from the finding and why, blocked
and stale findings, new problems, results against the baseline, and questions
still open. Name the branch to review.

**Never push, and never merge into the owner's branch.**

## Done when

- `plan` lists nothing left to fix under the same `--only`.
- Every `fixed` finding has a commit on `<run>/fixes` that a second agent
  checked.
- The **Baseline** is no worse than when you started.
