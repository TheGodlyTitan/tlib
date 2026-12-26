# Isolation and preservation

## Allocating worktrees

1. Choose one full baseline revision for all parallel writers.
2. Create each worktree from that revision on its own branch.
3. In each, confirm `git rev-parse HEAD` equals the baseline and the tree is
   clean.
4. Check that every accepted prerequisite is actually in the baseline.
5. Supply what Git does not carry, such as ignored configuration, or say that it
   is missing. Never copy secrets without authorization.

## Preserving partial work

Record the state first, then preserve it without altering the original checkout.

- A patch holds tracked changes: `git diff --binary` for unstaged and
  `git diff --binary --cached` for staged. Untracked files need separate copies.
- `git stash` changes the checkout and can mix owners. Use it only on your own
  work, when authorized.
- A snapshot tree, below, holds the exact contents and gives them an identifier.

## Snapshot of a dirty target

This produces a tree ID without touching the real index. Run it in a POSIX
shell from the repository root, with exact paths in place of `<paths>`.
PowerShell pipelines can corrupt the NUL-separated data.

Stop and report the target unavailable if `git ls-files -u -- <paths>` prints
anything, since an unmerged entry has no single content.

**Staged view:**

```bash
tmp="$(mktemp -d)"
GIT_INDEX_FILE="$tmp/staged" git read-tree --empty
git ls-files -s -z -- <paths> |
  GIT_INDEX_FILE="$tmp/staged" git update-index -z --index-info
GIT_INDEX_FILE="$tmp/staged" git write-tree
```

**Working-tree view,** which starts again from the same staged entries:

```bash
GIT_INDEX_FILE="$tmp/worktree" git read-tree --empty
git ls-files -s -z -- <paths> |
  GIT_INDEX_FILE="$tmp/worktree" git update-index -z --index-info
git ls-files -z -- <paths> |
  GIT_INDEX_FILE="$tmp/worktree" git update-index --add --remove -z --stdin
GIT_INDEX_FILE="$tmp/worktree" git update-index --add -- <approved-untracked>
GIT_INDEX_FILE="$tmp/worktree" git write-tree
```

Omit the second-to-last line when no untracked file is approved.

- Label each view separately, even when the IDs match.
- A file staged with `git add -N` appears empty in the staged view. Say so.
- In a sparse checkout, absent files look deleted. Keep them out of the scope.
- Record the scope and the approved untracked paths in the artifact reference.
- Git can prune an unreferenced tree. When authorized, keep it with a commit and
  a private ref:
  `git update-ref refs/snapshots/<task> "$(git commit-tree <tree> -p HEAD -m snapshot)"`.
- Before reusing a label, repeat the same view and scope and compare the IDs.

For one file outside Git, use the SHA-256 of its bytes.

## Removing a worktree

1. Confirm the work is integrated or preserved.
2. Run `git status --short --ignored` in it and account for every line.
3. Use `git worktree remove` without `--force`. If it refuses, find out why.
4. Confirm that both the registration and the directory are gone. Git can
   deregister a worktree and still leave the directory behind, especially when a
   process holds a file open.
