# Branch Workflow Restoration

## 1. Overview

**Restore** the deleted `dev-workflow` skill as `.claude/skills/branch-workflow/`,
repairing the three stale references that caused it to rot, condensing its two
densest references, and adding the three things the last branch proved were
missing: the worktree convention, a re-planning procedure, and a home for the
approval ledger it invented mid-flight. **Add** `branch_state.py` to make
branch and worktree state a computed fact rather than a hand-maintained one.

**Problem solved.** `.local/claude/branches/` holds 24 record directories and an
active development practice, and no skill governs any of it. An agent asked to
"run the phases of a branch" has nothing to load.

**Why necessary.** This is the largest gap in the infrastructure. Every other
proposal improves something that exists; this one restores something that was
working, was deleted, and whose absence leaves the repository's primary
development workflow undefined. The branch records keep accumulating regardless.

## 2. Current state

### The skill is gone

`git ls-tree HEAD .claude/skills/` lists `dev-workflow`. `git status` shows all
13 files deleted in the working tree, unstaged. They were copied to
`.local/claude/old-skills/dev-workflow/` (1,201 lines), which is gitignored and
therefore does not load.

### Why it rotted

Three stale references in its own text:

| Where | Says | Reality |
|---|---|---|
| `SKILL.md:54`, `final-review.md:25`, `proposals.md:9` | records live in `.local/branches/<branch>/` | `.local/claude/branches/<branch>/` |
| `SKILL.md:74` | "apply the docstring-writing skill's Generated descriptions rule" | `docstring-writing` deleted in `220c6b0` |

That is three files naming the wrong record root, not one line.

One cross-reference survived and is still correct: `run-phases.md` and
`roadmap.md` both defer to `agent-orchestration`'s `references/parallel.md`.
The two skills were designed to compose, and `agent-orchestration` is intact.

### What the last branch actually did, and what the skill never said

```
$ git worktree list
C:/.../scrydex.py                        [code-standardization]
C:/Users/albie/AppData/Local/Temp/cs-5c  [cs-5c]      ← still present
C:/Users/albie/AppData/Local/Temp/cs-5d  [cs-5d]      ← for a branch already
C:/Users/albie/AppData/Local/Temp/cs-6b  [cs-6b]         filed under __completed__/
C:/Users/albie/AppData/Local/Temp/cs-6d  [cs-6d]
C:/Users/albie/AppData/Local/Temp/cs-8a  [cs-8a]
```

Five parallel phases ran in `<parent-initials>-<phase-id>` branches, each in its
own worktree under `%TEMP%`, merged one at a time (`git log`: five "Merge branch
'cs-*'" commits). The retired skill says to give each parallel agent "its own
worktree and temporary branch" and names none of: the branch naming convention,
where worktrees live, or **who removes them**. Nothing did.

### The phase plan broke down and the skill had no answer

`progress.md`, verbatim:

> **Superseded on 2026-12-19.** Rows 7d through 12c were completed as one
> mechanical sweep rather than phase by phase; see the final section. Their
> statuses above are left as the dispatcher last wrote them. `final` remains
> open.

14 of 38 phases collapsed into one pass, the status table deliberately left
stale, and the final review never run. The skill has no re-planning procedure,
so this was handled ad hoc.

### Two mechanisms invented mid-branch with no home

- `verify-scope.ps1`, 269 lines (see `scope-verification-runner`).
- `schema-approvals.json`, 253 lines — a record of which model-schema
  description changes the owner approved. A real approval mechanism with no
  skill, no script, and no template behind it.

**Limitations summarized:** no skill; a working predecessor rotting in a
gitignored directory; an undocumented worktree convention leaving five orphans;
no re-planning procedure despite a documented plan collapse; two bespoke
mechanisms with no home; and a final review that never happened.

Evidence: `audit.md` §3.1, §3.7, §4; `notes.md`.

## 3. Proposed solution

### Restore, repair, condense

`.claude/skills/branch-workflow/`, sourced from
`.local/claude/old-skills/dev-workflow/`. **All seven source references are
restored** — `designing.md` and `evaluating.md` are cited by `SKILL.md:45` and
`references/proposals.md:140-141`, so omitting them would ship the skill with two
dangling references, which is the failure mode that retired its predecessor:

```text
branch-workflow/
├── SKILL.md              ~90 lines: size the task, the 4 stages, record layout,
│                         rules for every stage
├── references/
│   ├── proposals.md      (186) kept near-verbatim — the proposal structure
│   ├── designing.md      (40)  kept — cited by SKILL.md:45 and proposals.md:140
│   ├── evaluating.md     (43)  kept — cited by SKILL.md:45 and proposals.md:141
│   ├── roadmap.md        (74)  kept near-verbatim — phase fields, ordering, size
│   ├── prepare.md        (22)  condensed; the digest step delegated to a script
│   ├── run-phases.md     (81)  condensed; worktree convention added
│   ├── final-review.md   (47)  kept; path corrected
│   └── replanning.md     NEW, ~25 lines
├── assets/
│   ├── progress-template.md   kept
│   ├── report-template.md     kept
│   └── approvals-template.json  NEW — a home for the schema-approval ledger
└── scripts/
    ├── check_proposal.py  (233) kept — the phase selector
    ├── verify_report.py   (178) kept — report structure
    ├── test_checkers.py   (150) kept
    ├── branch_state.py    NEW
    └── test_branch_state.py  NEW
```

**Repairs:** every `.local/branches/` → `.local/claude/branches/`; the
`docstring-writing` citation → `python-standards` (`references/docs.md`, which
owns generated descriptions now); `verify_report.py`'s example path.

**Condensations.** `run-phases.md` step 1 is a 12-sentence paragraph covering
resume, drift detection, worktree inspection, reconciliation and attempt
accounting. Three of those five are now `branch_state.py`'s output, so the prose
shrinks to "run the script, pause on drift". This is the pattern throughout:
the retired skill is dense because it describes operations in prose that should
be commands.

### `branch_state.py` — the state an agent currently reconstructs by hand

```
python .claude/skills/branch-workflow/scripts/branch_state.py --repo . [--branch <name>] [--json]
```

Reports, deterministically:

| Field | Replaces |
|---|---|
| Current branch, HEAD, merge base with the target | `prepare.md` step 3, by hand |
| SHA-256 of `proposal.md` and `evidence.md`, compared to the digests recorded in `progress.md` | `progress.md` header, by hand, every dispatch |
| Every worktree, its branch, its HEAD, and **whether that branch is already merged into the parent** | Nothing — which is why five orphans exist |
| Staged / unstaged / untracked, per worktree | `run-phases.md` step 1, by hand |
| Record directory: present files, missing files, lifecycle position | Nothing |
| Phase table parsed from `progress.md`: status counts, blocked, attempts remaining | Read by hand each dispatch |

Exit non-zero on digest mismatch or an orphaned worktree. This is the
"deterministic orchestration script" `agent-vs-skills.md` asks for, scoped to
the one thing a branch actually needs.

### The worktree convention, written down

Added to `run-phases.md`:

- Branch name: `<parent-initials>-<phase-id>` (`cs-5c` for phase 5c of
  `code-standardization`) — the convention already in use.
- Location: a temporary directory, not inside the repository. Recorded in
  `progress.md` at dispatch.
- **Removal: the orchestrator removes a worktree immediately after merging its
  branch and recording the integrated commit.** `branch_state.py` reports any
  worktree whose branch is already merged as an orphan, and exits non-zero.
- The five existing orphans are removed as step 1 of the plan.

### `references/replanning.md` — the procedure the collapse needed

~25 lines, triggered when the orchestrator finds the remaining phases are
wrongly sized (too fine, too coarse, or superseded by a change in the tree):

1. Stop dispatching. Do not silently execute a different plan.
2. State the divergence and its cause in `progress.md`.
3. If the remaining work still delivers the approved outcome with the approved
   scope, the orchestrator may **merge adjacent phases** and record the new
   grouping — no fresh approval needed, because scope is unchanged.
4. If scope, "Done when", or the approved outcome would change, that is a
   proposal amendment and **stops for the Owner** — the existing rule.
5. Rewrite the phase table to match what will actually be run. A stale table is
   a defect, not a historical record; the record of what happened is the
   progress log beneath it.
6. The final independent review is never merged away.

Step 3 is the one that would have legitimized what the last branch did. Step 5
is the one it got wrong.

### Components

| Component | Change |
|---|---|
| `.claude/skills/branch-workflow/` | **New** (restored, 15 files) |
| `.claude/skills/dev-workflow/` | **Removed** — stage the already-made deletion |
| `.local/claude/old-skills/dev-workflow/` | **Removed** once the restore is verified |
| 5 stale worktrees | **Removed** |
| `references/replanning.md`, `assets/approvals-template.json`, `scripts/branch_state.py` | **New** |
| `agent-orchestration` | **Unchanged** — referenced, not duplicated |
| Branch record format and `__completed__/` layout | **Unchanged** — it works |

## 4. Expected improvements

**Measurable:**

- 0 → 1 skill governing a practice with 24 existing record directories.
- 5 → 0 orphaned worktrees, and a check that exits non-zero on the sixth.
- Digest verification: hand-transcribed → one command.
- `check_infra.py` reports the restored skill clean, where the retired one has
  three stale references.

**Anticipated:**

- *Reliability:* resumability stops depending on an agent correctly
  reconstructing branch state from `git status` across five checkouts.
- *Owner intervention:* the re-planning procedure gives the orchestrator a
  sanctioned path for a mis-sized plan, instead of the choice between stopping
  and improvising. The last branch improvised.
- *Token consumption:* `run-phases.md` and `prepare.md` shrink because their
  prose becomes a script invocation. Magnitude unmeasured; the before-sizes are
  81 and 22 lines.
- *Execution time:* unmeasured.

**Explicitly not claimed:** no improvement to proposal or review *quality* —
`proposals.md`, `roadmap.md` and `final-review.md` are kept because they already
work.

## 5. Executor mapping

| Stage | Step | Executor |
|---|---|---|
| Discover | Identify what to improve | **Owner** (and Agent, collaboratively) |
| Discover | Record ideas in `notes.md` | **Owner** |
| Propose | Inspect the tree, measure the baseline | **Agent** + **Code** (the checkers) |
| Propose | Define scope, phases, gates, acceptance criteria | **Agent** |
| Propose | Validate proposal structure | **Code** — `check_proposal.py` |
| Propose | **Approve** | **Owner** |
| Prepare | Bind proposal digest to `progress.md` | **Code** — `branch_state.py` |
| Prepare | Create branch, confirm clean state | **Code** — `branch_state.py` |
| Prepare | Resolve phase scope against the approved tree | **Code** — `verify_scope.py` |
| Run | Select eligible phases | **Code** — `check_proposal.py --phase` |
| Run | Assemble the brief | **Agent** (per `agent-orchestration`) |
| Run | Implement a phase | **Agent** |
| Run | Verify scope and gates | **Code** — `verify_scope.py` |
| Run | Merge, record the integrated commit | **Agent** |
| Run | Remove the merged worktree | **Code**, checked by `branch_state.py` |
| Run | Decide a plan is mis-sized | **Agent** — `replanning.md` |
| Run | Approve a scope change | **Owner** |
| Review | Independent review | **Agent**, fresh context |
| Review | Re-run every gate on the reviewed commit | **Code** |
| Review | Validate report structure | **Code** — `verify_report.py` |
| Finish | **Merge to main, publish** | **Owner** |
| Finish | Archive the record, clean up worktrees | **Code** |
| Retrospect | Review the execution | **Agent** — `agent-retrospective` |

**Converted to deterministic:** digest binding, worktree reconciliation,
cross-checkout state inspection, phase-table parsing, lifecycle position. All
five were prose instructions in `run-phases.md` step 1 and `prepare.md`.

**Must stay probabilistic:** proposal design, phase sizing, brief assembly,
implementation, review judgment, and the re-planning decision. Every one is a
judgment about what the work *is*, not about what the repository *contains*.

**Must stay with the Owner:** approval, scope changes, and the merge. The
retired skill's rule — "Only the owner merges" — is preserved verbatim, and
`project-settings-and-permissions` makes `git push` a denied operation so the
boundary is enforced rather than stated.

## 6. Implementation plan

**Additions:** the skill directory (16 files), of which 3 are new content
(`replanning.md`, `approvals-template.json`, `branch_state.py` + its test) and
13 are restored from the source.

**Modifications:** three stale references repaired; `prepare.md` and
`run-phases.md` condensed; `python-standards` cited in place of
`docstring-writing`.

**Removals:** `.claude/skills/dev-workflow/` (stage the deletion);
`.local/claude/old-skills/dev-workflow/` once verified; 5 stale worktrees.

**Steps — independently verifiable:**

| # | Deliverable | Verify |
|---|---|---|
| 1 | Remove the 5 orphaned worktrees | `git worktree list` shows one entry |
| 2 | Restore all 13 source files verbatim as `branch-workflow/`; rename frontmatter `name` | `check_skill.py branch-workflow --strict` → `[OK]`; `references/` holds 7 files |
| 3 | Repair the three stale references | `grep` finds no `.local/branches/` or `docstring-writing`; `check_infra.py` pass 2 clean |
| 4 | `branch_state.py` + `test_branch_state.py` | Run against `code-standardization`: reproduces its recorded base commit, digests and (before step 1) the 5 orphans |
| 5 | Condense `prepare.md` and `run-phases.md` against the new script | Both shorter; no instruction lost that the script does not now perform |
| 6 | `references/replanning.md` | Reviewed against what the last branch actually did |
| 7 | `assets/approvals-template.json` generalized from `schema-approvals.json` | Round-trips the existing 253-line ledger |
| 8 | Dry-run the restored skill on one small real branch | A proposal validated by `check_proposal.py`, one phase run, one gate passed |
| 9 | Remove `.local/claude/old-skills/dev-workflow/` | Directory gone; `git show` retrieves it |

Steps 1 and 4 are valuable alone. Step 8 is the only end-to-end proof and must
not be skipped — `agent-skills` §5 step 4 requires a dry run on a real task.

**Migration.** The 12 live branch records keep their format. `progress.md` for
any resumed branch gains nothing mandatory; `branch_state.py` reads the table
that is already there. `code-standardization`'s `final` phase remains open and
is the natural candidate for step 8 — it is a self-contained independent review
that was planned, approved and never run.

**Testing.** `test_checkers.py` (existing) covers the two restored scripts;
`test_branch_state.py` is new and mandatory. Step 8 is the end-to-end dry run.
Routing evals per `agent-skills` §5 step 3: "run the phases of branch X",
"review this proposal", "prepare the approved branch" must trigger it;
"simplify this function", "fix this bug" must not.

**Documentation.** `project-context-rewrite`'s Skills table names it. No other
document changes — `agent-orchestration` is referenced, not edited.

## 7. Dependencies

- **Depends on** `scope-verification-runner` for the phase gate. Partial
  ordering: `branch-workflow` can ship referencing `verify_scope.py` as the gate
  while that script is in progress, but step 8's dry run needs it. **Recommended:
  land `verify_scope.py` first.**
- **Depends on** `skill-inventory-cleanup` to *not* delete
  `.local/claude/old-skills/dev-workflow/` before step 2 consumes it.
- **Benefits from** `infrastructure-integrity-checks`: step 3's verification is
  that checker. Without it, the repair is asserted rather than proven.
- **Feeds** `memory-and-retrospection`: stage 6 of the lifecycle is the
  retrospective, and the restored skill is what triggers it.
- **Shares** nothing with `standards-enforcement-automation` except that phase
  gates invoke the same checkers — and therefore need that proposal's
  invocation fix to be correct.
- **Conflicts:** none. It restores a skill nothing currently occupies.
- **Platform:** `git worktree` behaviour on Windows with a OneDrive-backed
  repository is the one environmental unknown; the last branch used `%TEMP%`
  successfully, which the convention codifies.

## 8. Alternatives and trade-offs

| Alternative | Why not |
|---|---|
| Write a new workflow skill from `branch-workflow.md` alone | Discards 1,201 lines of working, battle-tested material including two validated scripts. The design doc is a six-stage outline; the retired skill is an implementation |
| Restore verbatim, repair nothing | Reinstates three stale references and the two gaps the last branch exposed. It would rot again the same way |
| Keep it in `.local/` and load it by hand | Gitignored, so it does not load as a skill. This is today, and the result is that no workflow governs 24 record directories |
| Adopt the design doc's `complete/` + `in-progress/` + `backlogged/` layout | A migration of 21 directories to replace a working one-prefix convention. The only real defect is the 4 unlabelled empty dirs, which a `BACKLOG.md` fixes |
| Split into two skills (propose / execute) | Both trigger sets fire on the same prompts ("work on branch X"). `agent-skills` §3: extend rather than split when triggers are shared |
| Leave it deleted | The practice continues without governance, and the next branch reinvents `verify-scope.ps1` |

**Costs and risks:**

- **Restoring something that was deliberately deleted.** The strongest
  objection. But the deletion appears to be part of the in-flight
  `.agents/` → `.claude/` reorganization (`audit.md` §3.11), not a decision to
  abandon the workflow — the records kept being written. **D-1 settles it.**
- **Density.** `run-phases.md` is near-unreadable; a fresh agent may not follow
  it correctly. Step 5 is the mitigation and it is the step most likely to be
  under-done. Condensing prose into a script is the only durable fix.
- **Over-process.** A six-stage lifecycle with digests and gates is heavy. The
  retired skill's first section — "A small, clear, easily undone change skips
  this workflow" — is the guard, and it is kept verbatim.
- **`branch_state.py` scope creep.** The temptation is to make it manage
  branches. It must only *report*. Mutation stays with the agent and the owner.

**Improving existing infrastructure instead?** This proposal is entirely that:
13 of 16 files are restored unchanged, and the new content exists only because
the last branch demonstrated a specific gap.

## 9. Acceptance criteria

1. `.claude/skills/branch-workflow/` exists and `check_skill.py --strict` exits 0.
2. `grep -rn '\.local/branches/\|docstring-writing' .claude/skills/branch-workflow/`
   returns nothing — all three occurrences of the wrong record root
   (`SKILL.md`, `final-review.md`, `proposals.md`) are corrected.
3. `check_infra.py` pass 2 reports no unresolved reference from the skill.
4. `git worktree list` shows exactly one worktree, and `branch_state.py` exits
   non-zero when a merged branch's worktree is deliberately re-created.
5. `branch_state.py --branch code-standardization` reproduces the base commit
   and both digests recorded in that branch's `progress.md`.
6. `test_branch_state.py` and `test_checkers.py` both pass.
7. A dry run on one real branch produces a `check_proposal.py`-valid proposal,
   one completed phase with a passing gate, and a `verify_report.py`-valid
   report.
8. Routing evals: three triggering prompts fire the skill; two near-misses
   do not.
9. `references/replanning.md` exists and states step 3 (merge adjacent phases
   without re-approval when scope is unchanged) and step 5 (the table is
   rewritten, not left stale).

1–6 are deterministic. 7–8 require judgment and must be reported honestly,
including if inconclusive.

## 10. Priority and effort

| Dimension | Assessment |
|---|---|
| Impact | **Highest in the set.** It is the only proposal addressing a workflow that is actively in use and entirely ungoverned |
| Complexity | **Moderate.** The restore is mechanical; `branch_state.py` is a focused git-and-parse script; condensing `run-phases.md` without losing a rule is the hard part |
| Effort | The largest single proposal. Steps 1–3 are hours; step 4 is a day; step 5 needs care; step 8 needs a real branch |
| Maintenance | **Moderate** — 16 files. Lower than the retired version, because the script replaces the prose most likely to rot |
| Risk | **Moderate.** Over-process is the failure mode, and the skill's own "size the task first" section is the guard. Restoring a deliberately-deleted skill needs D-1 answered first |
| Priority | **P0 by impact, P1 by sequencing.** Land `verify_scope.py` and `check_infra.py` first so this ships verified and gated |

## 11. Owner decisions

| # | Decision | Type | Recommendation |
|---|---|---|---|
| D-1 | Was `dev-workflow` deleted deliberately, or as collateral of the `.agents/` → `.claude/` move? | Architectural | **Assumed collateral; must be confirmed before anything else here.** The records kept being written and the practice continued, which is evidence of collateral. If it was deliberate, this entire proposal is void and the branch records need a different answer |
| D-2 | Restore as `branch-workflow`, or keep the name `dev-workflow`? | Personal preference (naming) | **`branch-workflow`.** It matches the design document, describes the unit of work, and avoids implying it governs all development |
| D-3 | Adopt the design doc's three-directory record layout, or keep `__completed__/`? | Workflow preference | **Keep `__completed__/`**, and add a `BACKLOG.md` listing the 4 empty directories with one line each. A 21-directory migration to replace a working convention is churn |
| D-4 | Should the schema-approval ledger become a standing asset, or was it one-off? | Workflow preference | **Standing asset.** 253 lines of owner approvals is a mechanism, and the next docstring-touching branch will need it. Low cost: one template file |
| D-5 | Should `code-standardization`'s open `final` phase be the dry run? | Implementation | **Yes.** It is planned, approved, self-contained, and currently unrun. It tests the skill on real work instead of a fixture |
| D-6 | Keep `prepare.md`'s digest-approval ceremony at all? | Workflow preference | **Keep, now that it is a script.** Hand-transcribed digests are friction; `branch_state.py --json` makes it free, and it is what makes "approved" mean a specific document |

### 11a. Owner answers

D-1 - It was removed, due to it not fitting the exact workflow I has envisioned. A updated skill that correctly intergrates it is needed.
D-2 - Branch workflow better delerves the workflow I envisioned compated to `dev-workflow`
D-3 - I would prefer `completed/` and a `backlogged/`. backlogged can have empty directories.
D-4 - Use Recommendation
D-5 - Use Recommendation
D-6 - Use Recommendation

**D-1 blocks everything else in this proposal.** D-2 to D-6 shape it.

## 12. References

**Source documents**

- `.local/claude/branch-workflow.md` — the six-stage lifecycle, directory
  structure and open questions
- `.local/claude/old-skills/dev-workflow/` — the implementation being restored
  (13 files, 1,201 lines)
- `.local/claude/agent-vs-skills.md` §Agent Orchestration — "Deterministic
  orchestration operations should be implemented as reusable scripts"

**Codebase**

- `git ls-tree HEAD .claude/skills/` and `git status` — the deletion
- `git worktree list`, `git log --oneline | grep Merge` — the real workflow
- `.local/claude/branches/__completed__/code-standardization/progress.md` — the
  "Superseded on 2026-12-19" paragraph; the 38-phase table; the digest header
- `.local/claude/branches/__completed__/code-standardization/schema-approvals.json`
  — the invented approval ledger
- `.claude/skills/agent-orchestration/references/parallel.md` — the surviving
  cross-reference
- `.claude/skills/python-standards/references/docs.md` — replaces the
  `docstring-writing` citation

**Related proposals**

- `scope-verification-runner` — supplies the phase gate; land first
- `infrastructure-integrity-checks` — verifies the repair
- `skill-inventory-cleanup` — must not delete the source before step 2
- `memory-and-retrospection` — stage 6 of the restored lifecycle
- `project-settings-and-permissions` — enforces "only the owner merges"

**Supporting evidence** — `audit.md` §3.1, §3.7, §4, §5; `notes.md`.
