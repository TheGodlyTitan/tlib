---
name: better-git
description: >
  Performs Git repository work without losing anyone's changes: branches,
  worktrees, scoped commits, preserving dirty state, and integrating several
  branches or worker results in order. Use when asked to commit, branch, create
  or remove a worktree, merge, rebase or cherry-pick, resolve conflicts, fetch
  or push, save uncommitted work, or identify the exact revision or dirty
  snapshot being handed over. Not for reviewing a diff.
metadata:
  version: "1.0.0"
---

# Better Git

Know the exact state before changing it, and report the exact state after. A
branch name is not proof of which work it holds.

Git is the only record of repository state. Keep no second one. Project rules
for branches, messages and pushes take precedence over this skill.

## Workflow

### 1. Inspect before any mutation (Agent and Code)

Establish the repository, worktree, full revision, branch or detached state,
unfinished merge, rebase or cherry-pick, and staged, unstaged and untracked
work. List worktrees, and check stashes when relevant. Changes you did not make
belong to someone else. Preserve them and any unfinished operation.

### 2. Isolate when needed (Agent)

Parallel writers each get their own worktree on one agreed full revision.
Confirm the actual baseline in each worktree, including those the host created.
If isolation is unavailable, say so and work serially. Read
`references/isolation-and-preservation.md` before allocating worktrees,
preserving partial work, or removing a worktree.

### 3. Commit (Agent)

- Commit only with authorization, and only the authorized scope.
- Stage exact paths. Where a file also holds unrelated edits, stage only your
  hunks. If they cannot be separated safely, isolate or stop and ask.
- Read the final staged diff. It must contain only authorized changes.
- Follow the project's message convention.
- Afterwards, check the commit and the worktree again, because hooks can change
  either.

### 4. Integrate (Agent and Code)

Integrate accepted work one input at a time, in plan order, recording the full
revision after each. Read `references/integration.md` for several inputs or a
conflict. Checks that passed on an input do not cover the combination.

### 5. Report and clean up (Agent)

- Return the workspace, base revision and exact target in the format in
  `references/shared-formats.md`.
- Fetch and push only when authorized. Before a push, confirm the remote, the
  branch and its effect. Never force-push without explicit approval.
- List the branches and worktrees this run created. Remove one only when that is
  authorized, its work is integrated or preserved, and you have checked it for
  staged, untracked and ignored leftovers.

## Boundaries

- Never discard, reset, clean or overwrite changes outside your own work without
  the owner's explicit approval.
- Do not decide task order, accept worker results, or declare a target verified.
- Creating a pull request is a separate authorized action on the host.
- If a write or a tool is unavailable, return what you observed and name the
  limit. Never report a mutation you did not confirm.
