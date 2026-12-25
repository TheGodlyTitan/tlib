---
name: bug-fix
description: >
  Fix selected project issues, plan a batch or recover a paused fix run from issue reports, hunt findings or a legacy findings.md. Use for applying, checking or resuming verified fixes. Excludes new bug sweeps, diff review and debugging an isolated failure without an issue record.
metadata:
  version: "2.1.0"
---

# Bug fix

For project issue IDs, a registry, or HUNT-NNN.md, follow
references/project-fix.md and the shared
`.agents/skills/bug-hunt/references/registry.md`, then stop.
Until cutover the workflow below handles legacy findings.md requests.

## Legacy workflow

Fix the findings of a complete hunt and prove each fix. Do not go looking for new
problems. One you meet is proved, checked and settled in this run: see **New
problems**.

**Command:** `bug-fix <findings.md> [--only <severities or IDs>] [--agents <n>]`.
At most `n` agents run at once, 4 by default.
**Resume:** the same command. See **Resume**.

`findings.md` is the index and the tracker. Each row links to the module report
that holds the evidence and the proposed fix. Do not keep a second tracker.
Only you, the main agent, change `findings.md`, and only through
`findings.py`. Nobody changes a finding that has a verdict. You do not need to
read the reports: fix agents and checkers do, one finding at a time.

`findings.py` below is `python .agents/skills/bug-hunt/scripts/findings.py`,
run from the repository root. The bug-hunt skill lists its commands.

## 1. Read

1. Read `findings.md`. If its status is not `complete`, stop: the hunt has to
   finish first.
2. If the hunt's folder has uncommitted changes, stop and ask the owner to
   commit them.
3. Work outside the repository folder, never in the owner's checkout:
   `git worktree add -b <run>/fixes <dir>/fixes HEAD`, where `<run>` is the
   name in the file's title. **From here on, `findings.md` means the copy in
   that worktree.**
4. Ask the owner any unanswered questions together, once, with their
   recommended answers. Record the replies with `--answer`. **Never answer for
   the owner.** Unanswered findings are left alone, and the rest go ahead. When
   an answer confirms today's behavior is right, set
   `--status declined --note <reason>`.
5. Choose the model that fixes each area with something to fix, the lowest that
   fits, and record it: `findings.py assign <findings.md> <area>... --fixer
   <model>`. Show the owner the choice with your first message. They may change it.
6. Run `findings.py plan <findings.md> [--only ...]`. Lanes share no source
   files and can run at the same time. Batches inside a lane run in order. Each
   batch names its fixer, the strongest one among its areas. If any planned file
   has uncommitted changes, stop and ask the owner. `plan` puts a finding behind
   the one named under **After**, and skips it while its **Depends** is not fixed.
7. Run the **Baseline** commands there, then **break the code on purpose and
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
skill. Use the fixer `plan` names. Do not restate a finding or add your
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
| The owner confirms today's behavior is right | `--status declined --note <reason>` |

Commit `findings.md` to `<run>/fixes`. Start the lane's next batch only after
this, from the updated branch.

## New problems

Fix agents and checkers hand back a problem they met as a drafted finding, proved
as `.agents/skills/bug-hunt/references/standards.md` says. There is no list for
anything less.

1. `findings.py add <findings.md> <draft>` numbers it and adds it as `unverified`.
2. An agent that did not write it follows
   `.agents/skills/bug-hunt/references/verifying.md` on that report. Then run
   `findings.py combine <run-dir>`. The model is the area's verifier, or its
   fixer if the area has none.
3. Fix it in this run like any other, or ask the owner if it has a question.

## Declined findings

The next hunt does not read this one, so it could report the behavior again.
Say what the code does, and that it is meant, in the docstring or guide the
finding names. One agent writes them all as one batch, and another checks it.
Leave out what no reader needs, such as input nobody would send, and say so in
your report.

## Resume

1. List the branches `<run>/*` and their worktrees. Use the `findings.md` on
   `<run>/fixes`. **Trust commits over it:** a merged commit names its hunt and finding,
   so set any it missed.
2. For each unmerged batch, discard uncommitted changes in its worktree, finish
   its remaining findings, then check and merge it.
3. Run `plan` again for the rest.

## Finish

1. Run every **Baseline** command on `<run>/fixes`.
2. Update the changelog there once, if the project has one. Run the code behind
   each line first.
3. Run `findings.py check <run-dir>`. Go back while anything is `unverified`.
   Commit `findings.md`.
4. Remove the batch worktrees and their merged branches. Keep `<run>/fixes`.

Report counts by status, fixes that differ from the finding and why, blocked
and stale findings, problems added in this run, what was declined and where it is
documented, results against the baseline, and questions
still open. Name the branch to review.

**Never push, and never merge into the owner's branch.**

## Done when

- `plan` lists nothing left to fix under the same `--only`.
- `findings.py check` is clean, and nothing is `unverified`.
- Every `fixed` finding has a commit on `<run>/fixes` that a second agent
  checked.
- The **Baseline** is no worse than when you started.
