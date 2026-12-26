# Better Git

Better Git handles repository isolation, preservation, commits, and integration. Use it when work needs a concrete baseline, allocated worktrees, or a repository operation. Recovery leads on continuing a stopped run and can request Git observations.

## Case, scope, and trigger

Two worker branches can start from different baselines, or an interrupted run can lead a successor to a clean checkout while the actual work remains dirty elsewhere. Branch names alone cannot establish that either candidate is the intended artifact. Better Git owns actual repository operations and Git target identity. Agents decides workspace needs and accepts worker results. Planning determines task order and gates. Recovery owns checkpoint and resume decisions. Verification judges a specific named target. Load for branching, worktrees, commits, preservation, or integration. Skip when an ordinary edit needs no repository state transition or when the request is only to review a diff.

Absorb the repository operations and ordering mechanics in workspace `agent-orchestration`, preserving its existing safeguards until parity. The build needs a core and two situation references. Maintain fixtures for dirty worktrees, mismatched bases, conflicts, and combined-target verification. Ordinary Git use already has dependable native commands. The best reason to skip a standalone implementation is a workflow dominated by small, serial edits with stable checkout practices.

## Workflow and components

1. **Agent and code** inspect the repository, workspace, revision, branch or detached state, unfinished operations, and staged, unstaged, and untracked work. Check stashes when relevant. Preserve unfinished operations and other owners’ changes before any mutation.
2. **Agent** provisions authorized isolation or observes host-created worktrees. Confirm each workspace’s actual full baseline and write scope before editing. If isolation is unavailable, report it for serial execution.
3. **Agent** commits authorized focused work. For an accepted uncommitted worker artifact, the acting agent identifies the authorized committer and scope. Inspect the index, stage in-scope paths or selected hunks, and confirm the final staged diff contains only authorized changes. Use authorized isolation or pause if unrelated changes cannot be separated safely, including edits within the same file. Use project message conventions. After hooks, observe actual commit and worktree state.
4. **Agent and code** integrate accepted artifacts in plan order, observing each resulting revision. Recheck moved candidates or destinations. Preserve conflict work and both inputs. Abort only this run’s operation when safe and authorized. If a later input fails, return the last good combined target, integrated and remaining inputs, and actual destination or conflict state. The acting agent applies gates to the fresh [change target](../MAP.md#change-target).
5. **Agent** returns workspace, base, and exact target, including an authorized immutable dirty snapshot where needed. Report unavailable state if it cannot be captured. Fetch and push are authorized Git operations; for push confirm destination and effects. Pull-request creation is a separate authorized host action. List worktrees and branches created by the run. Remove only authorized items once work is integrated or preserved and staged, untracked, and ignored leftovers have been checked.

For a dirty Git target, record the scope and approved untracked paths with its artifact reference. Use a temporary index via `GIT_INDEX_FILE`. Seed it with only the in-scope stage-zero entries read from the real index. For staged contents, write that tree with `git write-tree`. For working-tree contents, update a separately seeded temporary index with the exact in-scope tracked paths, including deletions, and only approved untracked files, then write that tree. Use the separate staged and working-tree labels when both views matter, even when their tree IDs coincide. Keep the trees reachable through the authorized artifact, and re-observe the same scope and view before reusing the label. Report the target unavailable if the scope includes unmerged index entries or relevant contents cannot be represented or retained. For one file outside Git, use SHA-256 of its bytes.

The future `SKILL.md` owns the inspection and authority workflow. Use `references/isolation-and-preservation.md` when allocating worktrees or preserving partial work before resumption. It covers baseline validation, staged and unstaged ownership, untracked files, the temporary-index tree procedure, and safe preservation that leaves the original inspection state available. Use `references/integration.md` for ordered combination, conflict handling, and producing a fresh target for verification. Git is the mechanical tool for state and repository operations. A wrapper script would repeat Git and obscure command scope. Keep no separate canonical repository state. The [map](../MAP.md#relationships) defines optional consumers and requesters. Standalone, use the owner’s repository request and authorized Git access. If write or tooling capabilities are unavailable, return live observations and name the limitation instead of assuming a mutation succeeded.

## End-to-end example

Two workers start from one confirmed revision. For an accepted uncommitted slice, the parent records its working-tree target using a temporary index scoped to the slice. The parent authorizes a commit after confirming that the staged diff leaves an unrelated hunk in the same file unstaged. The integrator records the first combined target. When the second input conflicts, it preserves the inputs and conflict work and reports the last good target and pending input. Once integration is resolved, the new exact target is checked before the acting agent advances the gate. Cleanup waits for preservation and a leftover-file check.

## Success criteria

- Two parallel writers start from the recorded full revision in distinct workspaces, or the caller receives an explicit isolation limitation.
- Test unfinished operations, host-created worktree baselines, unrelated staged edits and mixed unstaged hunks, hook changes, and a failed second integration. Preservation and cleanup protect untracked and ignored files.
- A temporary-index fixture checks separate staged and working-tree trees, untracked approval, a scoped deletion, and an unchanged real index. Verify a single file outside Git by SHA-256. Compare lost work, wrong-baseline errors, and coordination effort with ordinary Git use.

## Owner decision

**Where should integration occur?** Prefer an authorized isolated candidate workspace when it protects work already present. Use a shared destination only when it is the intended target and its state and permissions have been confirmed.
