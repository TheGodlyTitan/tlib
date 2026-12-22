# Agent Infrastructure Upgrade — Proposal Index

Eleven proposals from an audit of `.claude/`, the supplied design documents, and
24 branch records. Generated 2026-12-19 at HEAD `220c6b0`.

**Revised** after `project-agnostic-infrastructure.md` arrived: it introduced a
portability requirement the first pass did not have, and it overturned
architectural decision **A-1**, which had declined `.claude/rules/`. A-1 was
wrong on a documented fact — `.claude/rules/` is a native harness location with
`paths:` scoping (`code.claude.com/docs/en/claude-directory.md`), not an inert
convention. Two proposals were added (#10, #11); four proposals
plus `audit.md`, `architecture.md`, `index.md` and `roadmap.md` were revised.

**Read in this order:** [`audit.md`](audit.md) (what exists and what is broken)
→ [`architecture.md`](architecture.md) (where it should end up) →
[`roadmap.md`](roadmap.md) (in what order) → the proposals.

---

## The proposals

| # | Proposal | Does | Priority | Phase |
|---|---|---|---|---|
| 1 | [`project-settings-and-permissions`](project-settings-and-permissions/proposal.md) | Adds `.claude/settings.json`: deny rules for credit spend, `.env`, the 1.7 GB database; the hook registration block | **P0** | 1 |
| 2 | [`infrastructure-integrity-checks`](infrastructure-integrity-checks/proposal.md) | `check_infra.py` — makes `.claude/` self-checking; wires the existing skill checker into CI | **P1** | 1 |
| 3 | [`standards-enforcement-automation`](standards-enforcement-automation/proposal.md) | Wires the 5 `python-standards` checkers into CI and a hook; fixes a documented command that produces 42 false errors | **P1** | 1 |
| 4 | [`branch-workflow-restoration`](branch-workflow-restoration/proposal.md) | Restores the deleted `dev-workflow` skill as `branch-workflow`, repaired; adds `branch_state.py`, a worktree convention, a re-planning procedure | **P0** | 3 |
| 5 | [`scope-verification-runner`](scope-verification-runner/proposal.md) | `verify_scope.py` — replaces 269 lines of per-branch PowerShell that cannot run today | **P1** | 3 |
| 6 | [`project-context-rewrite`](project-context-rewrite/proposal.md) | Rewrites `CLAUDE.md`: drops ~45 lines duplicating an installed plugin, adds the 6 facts a session actually needs | **P1** | 4 |
| 7 | [`skill-inventory-cleanup`](skill-inventory-cleanup/proposal.md) | Removes a project fork of a plugin skill; resolves a namespace collision; deletes 3 stale skill copies | **P1** | 0 + 4 |
| 8 | [`memory-and-retrospection`](memory-and-retrospection/proposal.md) | Closes the improvement loop: one path authority, `memory/index.md`, the restored 76-question bank, `check_memory.py` | **P1** | 0 + 4 |
| 9 | [`progressive-rule-retrieval`](progressive-rule-retrieval/proposal.md) | **Largely superseded by #10's `paths:` scoping.** What remains is the `docs.md` split | **P3** | 5 |
| 10 | [`rules-domain-extraction`](rules-domain-extraction/proposal.md) | `.claude/rules/{project,python,agents,engineering}/`; relocates 8 standards out of project skills; writes 4 project rules; **overturns A-1** | **P1** | **2** |
| 11 | [`infrastructure-portability`](infrastructure-portability/proposal.md) | Packages the portable half as a personal plugin from a private marketplace. **Recommended: not yet** | **P2** | 5 |

Each directory holds `notes.md` (source ideas, measured evidence, what was
rejected while drafting) and `proposal.md` (the twelve required sections).

---

## What the audit found

**Working well, preserve:** `python-standards` (6,810 lines, and it took the
tree from 2,829 layout errors to 0); `agent-skills` v2.0.0's admission criteria;
`agent-orchestration`'s 94 lines; the branch record format; CI's refusal to hold
credentials.

**Broken now:**

- **`.claude/CLAUDE.md` has never been committed.** The only always-loaded file
  is untracked, so a fresh clone — and every `git worktree add` — has no project
  context at all. All five `%TEMP%` phase worktrees ran without it.
- A `[FAIL]` committed in `agent-retrospective` — a template cited in the wrong
  directory.
- The branch workflow skill **deleted**, with 24 record directories and an
  active practice left ungoverned.
- `python-standards/SKILL.md` documents an invocation producing **42 fabricated
  errors**.
- `verify-scope.ps1`, 269 lines, **cannot run** — every script path it invokes
  under `.agents/skills/` was deleted.
- **No project settings.** Global mode is auto-approve, and
  `pytest tests/integration` spends the owner's API credits.
- `CLAUDE.md` sections 1–4 are a **verbatim copy** of an installed plugin skill;
  `code-simplification` is a **fork** of another.
- Five orphaned worktrees for a completed branch.
- 14 project-authored checkers, **zero** invoked automatically.
- Three findings open since the only retrospective was written; two
  re-confirmed open during this audit.

**Declined from the source documents** (reasoning in `audit.md` §6 and
`architecture.md` §9): a parallel `standards/` tree (load tier is `paths:`
frontmatter, not a directory); `read_rule.py` with a generated index; five
execution-specialized agent definitions; the 11-directory memory taxonomy.

**No longer declined:** `.claude/rules/` itself. The first pass rejected it as
A-1 on the belief that the directory was inert. It is native, it supports
`paths:` path-scoping at both project and user scope. Documented at `code.claude.com/docs/en/claude-directory.md`; #10
implements it.

---

## Traceability — source document to proposal

| Source document | Status | Where it went |
|---|---|---|
| `agent-vs-skills.md` (271) | **Mostly implemented already** as `agent-orchestration`; permission isolation → #1 | #1 |
| `agent-developement.md` (24) | **Fully absorbed** into existing skills. No proposal needed | — |
| `skill-update.md` (31) | **Implemented** as `agent-skills` v2.0.0 | #2, #7 extend it |
| `skill-ideas/python-standards/notes.md` (76) | **Implemented** (5 of 12 references; 7 scoped out deliberately) | #3, #9 |
| `branch-workflow.md` (167) | Implemented, then **deleted** | #4, #5 |
| `session-retrospection.md` (104) | **Partially** — 76 questions compressed to 12 nouns | #8 restores them |
| `memory-management.md` (58) | **Not implemented** | #8 (two of eleven directories) |
| `agent-rules.md` (260) | **Substantially adopted** — its three loading tiers and path scoping turned out to be native; only `read_rule.py` and the generated index stay declined | #10; #9 (the declined remainder) |
| `skills-vs-rules.md` (179) | **Adopted**, principle and structure both | #10; #3 |
| `memory-management.md` — the portable/project axis | **Adopted** as a scope column, not a directory tree | #8, `architecture.md` §8 |
| `stashed/context-management.md` (0) | **Empty file.** Nothing to consider | — |
| `project-agnostic-infrastructure.md` (new) | **Adopted**, and it overturned A-1 | #10, #11; revisions to #6, #8, #9 and `architecture.md` |

No source document was ignored. `agent-rules.md` and `skills-vs-rules.md` were
substantially declined in the first pass and are now **substantially adopted** —
`project-agnostic-infrastructure.md` supplied the missing requirement, and
verifying the platform showed the mechanism they asked for already exists. Only
their `read_rule.py` and two-tree proposals remain declined, with a stated
re-entry condition.

---

## Owner decisions — consolidated

55 decisions across eleven proposals. **Six block work; the rest shape it.** The
tables below list the ones that change the architecture or the sequencing; each
proposal's §11 is authoritative for the rest.

### Blocking

| From | Decision | Recommendation |
|---|---|---|
| #4 D-1 | Was `dev-workflow` deleted deliberately, or as collateral of the `.agents/` → `.claude/` move? | **Assumed collateral.** If deliberate, all of Phase 2 is void |
| #1 D-1 | Deny `pytest tests/integration` outright, or ask? | **Deny.** An ask prompt in a long run gets approved by momentum |
| #1 D-2 | Deny `git push`? | **Deny.** `branch-workflow.md` already says publication is the owner's |
| #1 D-3 | Deny reading `.env`? | **Deny.** No agent task needs the key in context |
| #6 D-1 | Remove `CLAUDE.md` sections 1–4, given they duplicate an installed plugin? | **Remove.** Identical content stays available as a skill, and `ponytail` enforces its strongest part every response |
| #10 D-1 | Adopt `.claude/rules/` in four domains, overturning A-1? | **Yes.** A-1 was factually wrong about what the directory does. This gates #11 and reshapes #6, #8 and #9 |

### Architectural (contradict a supplied design document)

| From | Decision | Recommendation |
|---|---|---|
| #9 D-2 | Build `read_rule.py` + the generated index? | **Defer**, re-entry condition stated. Five of six capabilities already exist |

| #8 D-1 | Build the full 11-directory memory tree? | **No** (A-6). Two directories now; revisit at ~30 findings |
| — | Create the five execution-specialized agents? | **Decline** (A-2). Harness built-ins plus a brief cover it; the source document agrees |
| #7 D-1 | Remove `code-simplification`? | **Remove.** Fails all five counterfactual questions |
| #10 D-3 | Do the Validation checklists travel with the standard or stay with the skill workflow? | **With the standard.** They are the non-mechanical half of the same requirement. The place I hold the recommendation most loosely |
| #11 D-1 | Package the portable half as a plugin now, or wait for a second project? | **Wait.** The extraction (#10) delivers the structural value; distribution without a consumer is speculative. Flips immediately if project two is real |
| #11 D-2 | Where do portable rules live — `~/.claude/rules/`, inside a plugin skill, or generated per repo? | **`~/.claude/rules/`.** Documented as loading on the same terms as project scope, so it needs no generator and keeps native path scoping. Step 1 now only confirms it on the installed CLI version |

### Authority and boundaries

| From | Decision | Recommendation |
|---|---|---|
| #5 D-2 | Replace the hardcoded patch-hash whitelist with `--allow-path` + required reason? | **Yes.** Same tolerance, auditably, and it does not expire |
| #8 D-5 | Who closes a finding? | **Agent on verified evidence; Owner on rejection** |
| #3 D-1 | Should the `Standards` CI step block? | **Block the 3 that pass today; `check_imports` reports only** until its 14 retained exceptions can be expressed |
| #1 D-4 | Override `defaultMode` to `default` for this repository? | **No.** The deny rules work under auto mode |

### Workflow preference

| From | Decision | Recommendation |
|---|---|---|
| #4 D-3 | Three-directory record layout, or keep `__completed__/`? | **Keep**, plus a `BACKLOG.md` for the 4 empty dirs |
| #4 D-6 | Keep the proposal-digest ceremony? | **Keep, now that a script does it** |
| #8 D-6 | Per-session retrospectives as well as per-branch? | **Per-branch, plus per-session only on failures or significant decisions** |
| #8 D-2 | Restore the 76-question bank? | **Yes**, loaded only for full reviews |
| #8 D-3 | Should `collect_evidence.py` run verification commands (I-03)? | **Name them from CI; do not execute them** |
| #3 D-4 | The 105 `wide-line` warnings? | **Leave advisory.** Fixing them is a sweep with no defect behind it |
| #7 D-2 | Rename `agent-skills` → `skill-authoring`? | **Yes, after `check_infra.py` lands** |
| #9 D-1 | Split `docs.md` (486 lines)? | **Yes.** 1.5x the next largest file, 2.6x the comparable routing parent |

### Unresolved implementation questions

| From | Question | How it gets answered |
|---|---|---|
| #1 §7 | Does a project `deny` override a user `defaultMode: auto`? | Verify in #1 step 3 before relying on anything |
| #3 D-2 | Enable the `PostToolUse` hook? | **Measure first** (#3 step 4). Dropping it is acceptable |
| #3 D-3 | Should the checkers cover `examples/`? | Measure the violation count first |
| #2 D-1 | Should prose path-reference checking block CI? | **Warn first, fail after one clean sweep** |
| #5 D-3 | Where does the assertion-inventory comparison live? | **In `astcheck.py`** — it is AST comparison |

The full list, with rationale, is in each proposal's §11. Once answered, they
belong in `.claude/memory/decisions/agent-infrastructure.md` (created by #8).

---

## Assumptions on the record

1. **The working tree is mid-refactor.** 47 staged deletions under `.agents/`,
   13 unstaged under `.claude/skills/dev-workflow/`. Every proposal assumes that
   reorganization is committed first, **including `git add .claude/CLAUDE.md`**,
   which has never been committed at all. (`audit.md` §3.10a, §3.11)
2. **`dev-workflow`'s deletion was collateral, not deliberate.** #4 D-1.
3. **A project `deny` rule overrides the user-level auto mode.** Unverified;
   #1's premise.
4. **A `PostToolUse` hook receives the edited file path.** Unverified; the hook
   half of #2 and #3.
5. **`.local/` stays gitignored**, so branch records are local. (A-4)
6. **The installed plugins stay installed** — `ponytail`, `karpathy-guidelines`
   and `addy-agent-skills` are what make #6 and #7's removals safe.
7. **No token, latency or context measurements exist.** One retrospective, and
   it reports "Execution metrics: Unknown — no instrumentation." Every
   efficiency claim in these proposals is labelled anticipated, not measured.
8. **`.claude/rules/` and `~/.claude/rules/` both load natively, with `paths:`
   scoping.** Documented at `code.claude.com/docs/en/claude-directory.md`. #10's
   premise, and the reason #11 needs no rule-syncing generator. No minimum CLI
   version is documented, so step 1 confirms it on the installed build.
9. **`paths:` glob semantics are undocumented** — brace expansion, `**`, and the
   behaviour of a glob matching nothing. The design therefore uses only plain
   `**/*.py` and `src/**` forms, and a glob that matches nothing is treated as
   the primary silent-failure risk.
10. **Skill relative-path resolution inside a plugin is undocumented.** #11
    step 3 must verify it empirically rather than assume it.
11. **There is one project.** Every portability benefit is realized in a second
    one that does not yet exist. This is why #11 is last and recommended
    against for now.

---

## Scope

This is a design and proposal task. **Nothing in `.claude/` was modified.** The
supplied design documents are unchanged. The checkers run during the audit were
read-only; the two commands that write (`collect_evidence.py --output`,
anything under `scripts/`) were not invoked against the repository.
