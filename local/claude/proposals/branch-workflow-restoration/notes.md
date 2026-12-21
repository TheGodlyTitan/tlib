# Notes — branch workflow restoration

## Source ideas

- `branch-workflow.md` (167 lines) — the six-stage lifecycle: Discover,
  Propose, Develop, Review, Finish, Retrospection. Its §Directory Structure
  proposes `complete/` + `in-progress/` + `backlogged/`.
- The retired `dev-workflow` skill (13 files, 1,201 lines) — a *working*
  four-stage implementation of the same thing, with two validation scripts.
- `agent-vs-skills.md` §Agent Orchestration — decompose, identify
  dependencies, select models, verify before progressing.

## Evidence gathered

### The skill was deleted and nothing replaced it

```
$ git ls-tree -d --name-only HEAD .claude/skills/
.claude/skills/agent-orchestration
.claude/skills/code-simplification
.claude/skills/dev-workflow        ← in HEAD
.claude/skills/python-standards
.claude/skills/skill-lifecycle

$ git status --porcelain | grep dev-workflow
 D .claude/skills/dev-workflow/SKILL.md      ← deleted in worktree, unstaged
 D .claude/skills/dev-workflow/references/...  (12 more)
```

Copied to `.local/claude/old-skills/dev-workflow/`. Meanwhile
`.local/claude/branches/` holds 24 record directories and an active practice.

### Why it rotted — three stale references in its own text

```
$ grep -n 'local/branches\|docstring-writing\|agent-orchestration' \
       .local/claude/old-skills/dev-workflow/SKILL.md
58: `.local/branches/<branch>/`, where `/` becomes `-`.      ← actual: .local/claude/branches/
74: the docstring-writing skill's Generated descriptions rule ← deleted in 220c6b0
```

`references/run-phases.md` and `references/roadmap.md` both defer to
`references/parallel.md` of `agent-orchestration` — the one cross-reference
still valid, and evidence the two skills were designed to compose.

### The real workflow, reconstructed from git

```
$ git worktree list
C:/.../scrydex.py              220c6b0 [code-standardization]
C:/Users/albie/AppData/Local/Temp/cs-5c   b44f21d [cs-5c]
C:/Users/albie/AppData/Local/Temp/cs-5d   a3f7314 [cs-5d]
C:/Users/albie/AppData/Local/Temp/cs-6b   08847f7 [cs-6b]
C:/Users/albie/AppData/Local/Temp/cs-6d   917f8e7 [cs-6d]
C:/Users/albie/AppData/Local/Temp/cs-8a   9c238ae [cs-8a]

$ git log --oneline | grep Merge
0e0708e Merge branch 'cs-8a' into code-standardization
b37cf53 Merge branch 'cs-6d' into code-standardization
c6cc2ec Merge branch 'cs-6b' into code-standardization
46ed66f Merge branch 'cs-5d' into code-standardization
8cdb767 Merge branch 'cs-5c' into code-standardization
```

So: `<parent-initials>-<phase-id>` branches, one worktree each under `%TEMP%`,
merged one at a time into the parent. The retired skill says "give each agent
its own worktree and temporary branch" and names none of: the branch naming
convention, where worktrees live, or who removes them. **Five are still
there**, for a branch already filed under `__completed__/`.

### The phase plan broke down

`progress.md`, verbatim:

> **Superseded on 2026-12-19.** Rows 7d through 12c were completed as one
> mechanical sweep rather than phase by phase; see the final section. Their
> statuses above are left as the dispatcher last wrote them. `final` remains
> open.

14 of 38 phases collapsed into one pass. The skill has no procedure for
re-planning mid-run, so it was done ad hoc and the table was deliberately left
stale. This is the single most important lesson in the record and it is
recorded nowhere but in that paragraph.

### Record format, as actually used

| File | Lines (code-standardization) | Written by |
|---|---|---|
| `notes.md` | 72 | Owner |
| `proposal.md` | 697 | Proposal author |
| `evidence.md` | 91 | Proposal author |
| `progress.md` | 444 | Orchestrator |
| `schema-approvals.json` | 253 | **invented for this branch** |
| `verify-scope.ps1` | 269 | **invented for this branch** |
| `report.md` | — | never written; `final` phase still open |

The last three are the finding: two bespoke mechanisms invented mid-branch with
no home in the skill, and a final review that never happened.

### Directory lifecycle, as actually used

`__completed__/` (12), live (9, of which 4 empty). The design doc proposes
`complete/` + `in-progress/` + `backlogged/`. Reality uses one prefix directory
and treats empty dirs as the backlog. The reality is simpler and already
works; the empty-directory backlog is the only part worth fixing.

## What to keep from the retired skill

Near-verbatim: `references/roadmap.md` (phase fields, ordering, size),
`references/final-review.md` (the independent reviewer contract),
`references/proposals.md` (186 lines, the proposal structure), both scripts
(`check_proposal.py` 233 lines, `verify_report.py` 178 lines, with
`test_checkers.py`).

Needs repair: `SKILL.md` (two stale paths), `references/prepare.md` and
`references/run-phases.md` (dense to the point of unreadability — `run-phases.md`
step 1 is a 12-sentence paragraph).

## What to add

1. The worktree convention: naming, location, and **who removes them**.
2. A re-planning procedure, triggered by the observed failure.
3. `verify_scope.py` as a named gate (separate proposal).
4. Where the schema-approval ledger lives, if it is to recur.
