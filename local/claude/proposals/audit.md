# Agent Infrastructure Audit

Date: 2026-12-19. Repository: `scrydex.py`, branch `code-standardization`, HEAD `220c6b0`.

Every count and command result below was produced during this audit. Where a
fact could not be measured it is marked **unmeasured** rather than estimated.

---

## 1. What exists

### 1.1 `.claude/` — the whole tree

```text
.claude/
├── CLAUDE.md                 104 lines, always loaded
├── memory/
│   └── retrospectives/
│       ├── .gitkeep
│       └── code-standardization.md    the only retrospective in existence
└── skills/
    ├── agent-orchestration/   SKILL.md 94  + 2 references + 1 asset
    ├── agent-retrospective/   SKILL.md 54  + 1 reference + 1 asset + 3 scripts
    ├── agent-skills/          SKILL.md 112 + 2 references + 1 asset + 2 scripts
    ├── code-simplification/   SKILL.md 228 + 3 examples/
    └── python-standards/      SKILL.md 200 + 15 references + 11 scripts
```

Absent entirely: `settings.json`, `settings.local.json`, `agents/`, `hooks/`,
`commands/`, `rules/`, `standards/`, a top-level `scripts/`, and every memory
subtree except `retrospectives/`.

8,266 lines across all skill files. `python-standards` alone is 6,810 of the tree's files (82% of all
skill content, tests included).

### 1.2 Project configuration and deterministic tooling

| Mechanism | Where | Runs automatically? |
|---|---|---|
| `ruff check src tests examples` | `pyproject.toml`, CI step | Yes — CI |
| `mypy` (files = `src/scrydex`) | `pyproject.toml`, CI step | Yes — CI |
| `pytest tests/unit --cov --cov-report=term-missing --cov-fail-under=97` | CI step | Yes — CI |
| CI matrix 3.12 / 3.14, no credentials, no network | `.github/workflows/ci.yml` | Yes |
| 5 `python-standards` checkers | `.claude/skills/python-standards/scripts/` | **No** |
| 6 `python-standards` tools | same | No — invoked by hand |
| `check_skill.py` | `.claude/skills/agent-skills/scripts/` | **No** |
| `collect_evidence.py`, `validate_retrospective.py` | `.claude/skills/agent-retrospective/scripts/` | **No** |
| 6 script self-checks (`test_*.py`) | beside their scripts | **No** — not collected (`testpaths = ["tests"]`) |
| `graft` code graph (MCP + CLI) | `graft/`, user-level hooks | Yes — user-level hooks |

14 project-authored checkers and tools exist. **Zero** are invoked by CI, by a
hook, or by the test suite. Every one depends on an agent remembering to run it.

### 1.3 `.local/claude/` — design documents and branch records

| Document | Lines | Status |
|---|---|---|
| `agent-rules.md` | 260 | Not implemented |
| `agent-vs-skills.md` | 271 | Substantially implemented as `agent-orchestration` |
| `skills-vs-rules.md` | 179 | Not implemented (the rules half) |
| `branch-workflow.md` | 167 | Implemented, then **deleted** (see 3.1) |
| `session-retrospection.md` | 104 | Partially — 76 questions condensed to one sentence |
| `memory-management.md` | 58 | Not implemented; its own directory block is malformed |
| `agent-developement.md` | 24 | Fully absorbed into two skills |
| `skill-update.md` | 31 | Implemented as `agent-skills` v2.0.0 |
| `skill-ideas/python-standards/notes.md` | 76 | Implemented (5 of 12 references; 7 scoped out deliberately) |
| `stashed/context-management.md` | **0** | Empty file |

Branch records: 12 under `__completed__/`, 12 live, of which 4 are empty
directories (`improved-examples`, `market-handling`, `skills-update`,
`vision-client`) — an unlabelled backlog.

Retired skills kept under `.local/claude/old-skills/`: `dev-workflow` (1,201
lines, 13 files) and five `icollect-*` skills. `.local/skill-ideas/legacy/`
holds a third copy of several of them.

### 1.4 Installed plugin skills (user level, always available)

`ponytail`, `superpowers`, `addy-agent-skills` (25 skills), `karpathy-skills`.
These are not project infrastructure, but they occupy the same namespace the
project skills are selected from, and two project files duplicate them
verbatim (see 3.2 and 3.3).

---

## 2. What works well and should be preserved

**`python-standards` is the reference implementation of most of what the design
documents ask for.** It already does, without a `rules/` directory:

- Progressive disclosure through a routing table (`SKILL.md` → 5 references → 3
  sub-reference trees), with an explicit rule that a sub-reference is not read
  until its parent sends you there.
- A single source of truth per standard, plus a "Boundaries that catch people"
  section naming every place two references touch and which one wins.
- A stated precedence order: runtime correctness → CI → references → module.
- Deterministic enforcement for the mechanical parts, judgment reserved for the
  rest, and a Validation checklist per reference for what no script can see.
- Numbered diagnostic codes (`VIS001`–`VIS015`, `CAS001`–`CAS006`,
  `IMP001`–`IMP006`) with a line-level suppression syntax that requires a reason.
- No number stated twice: both column limits live in `pyproject.toml` and are
  read by `ruff_limits.py`.

Measured state of the tree under those checkers, run **from the repository root**:

```
check_style.py src tests    → 299 files, 0 errors, 105 warnings
check_naming.py src/scrydex → 231 modules, 0 errors, 0 warnings
lint_docs.py src            → 231 files, 0 errors, 5 review items
check_imports.py src ...    → 14 findings (7x IMP001 + 7x IMP003 on 7 statements)
```

The proposal baseline for the same tree at `6b44ed3` recorded **2,829 layout
errors and 169 warnings**. The standards work.

**`agent-skills` v2.0.0** states admission criteria, a counterfactual removal
test, and a knowledge-category split (model / skill / project) that is the
sharpest formulation of "do not teach what the model knows" in the tree. Its
`references/knowledge-separation.md` is the document every proposal here is
measured against.

**`agent-orchestration`** is 94 lines containing the tier table, the
delegate / do-not-delegate conditions, the one-deliverable-one-check brief
contract, and the orchestrator rules. Nothing in it is redundant.

**The branch record format** — `notes.md` (owner), `proposal.md` (approval
summary + roadmap), `evidence.md`, `progress.md` (dispatcher state),
`report.md` — carries state between agent sessions in files rather than chat
history, and demonstrably survived a 38-phase, multi-worktree run.

**CI's refusal to hold credentials** is a deliberate, well-documented safety
property. No proposal here weakens it.

---

## 3. Defects, gaps and contradictions

### 3.1 The branch workflow skill was deleted and nothing replaced it — P0

`git ls-tree HEAD .claude/skills/` lists `dev-workflow`. `git status` shows
`.claude/skills/dev-workflow/*` as deleted in the working tree, unstaged. The
13 files were copied to `.local/claude/old-skills/dev-workflow/`.

Consequence: `.local/claude/branches/` holds 24 record directories and an
active development practice, and **no skill governs any of it**. An agent asked
to "run the phases of a branch" has no workflow to load. This is the largest
single gap in the infrastructure.

Why it rotted, from its own text:

- It writes records to `.local/branches/<branch>/`. The actual directory is
  `.local/claude/branches/<branch>/`.
- It instructs "apply the docstring-writing skill's Generated descriptions
  rule". `docstring-writing` was deleted in `220c6b0`.
- `references/run-phases.md` and `references/roadmap.md` defer to
  `references/parallel.md` of `agent-orchestration` — the one cross-reference
  that is still valid.

### 3.2 `code-simplification` is a fork of an installed plugin skill — P1

`.claude/skills/code-simplification/SKILL.md` is a 229-line fork of the
331-line `addy-agent-skills:code-simplification` plugin skill, with the
examples split into `examples/` and one sentence added to the description.
`diff` confirms shared text throughout; the first three description sentences
are identical.

Four independent problems in one directory:

- **Trigger collision.** Its description competes with the installed plugin's
  for the same prompts. `agent-skills` §3 ("Keep descriptions disjoint")
  forbids exactly this.
- **Model knowledge.** "The Five Principles", "ASK BEFORE EVERY CHANGE",
  "comprehend before you simplify" — none meets an admission criterion in
  `references/knowledge-separation.md`.
- **Wrong language.** `examples/react.md` and `examples/typescript.md` in a
  repository with 299 Python files and no JavaScript.
- **Packaging.** `check_skill.py --strict` warns: non-standard top-level
  directory `examples/`.

It also duplicates the installed `ponytail` plugin, active in every session,
which pursues the same objective more aggressively.

### 3.3 `CLAUDE.md` sections 1–4 are a verbatim copy of an installed plugin skill — P1

`diff` of `.claude/CLAUDE.md` lines 20–62 against
`karpathy-skills/.../karpathy-guidelines/SKILL.md` lines 8–60 differs only in
heading depth and one dropped clause ("Push back when warranted"). 56 of 104 always-loaded lines restate a skill that is already available — and, in
this session, already reproduced in the system prompt.

Sections 5 (Pushback Is Welcome) and 6 (Skills and Specialized Workflows) are
owner-original and do meet admission criteria.

Further defects in the same file:

- Titled `# AGENTS.md` while named `CLAUDE.md`.
- The Directory Map omits `.claude/`, `examples/`, `graft/`, `endpoint/` and
  `build/`, and describes `docs/` as "Private development documentation" while
  `docs/` is the only committed documentation and `.local/` is the ignored one.
- No mention of the verification commands, the credit-spend hazard, or the
  branch record layout — the three facts a new session most needs.

### 3.4 `agent-retrospective` has three competing authorities for one path — P1

```
$ python check_skill.py .claude/skills/agent-retrospective/ --strict
[FAIL] SKILL.md references missing file: 'references/retrospective-template.md'
```

The template is at `assets/retrospective-template.md`. Separately, step 5 says
to write to "the relevant implementation directory" or
`.agent/retrospectives/<UTC-date>-<unique-session-id>.md`, while
`collect_evidence.py` computes `retrospective_path` as
`.claude/memory/retrospectives/<branch>.md`, and the one existing retrospective
sits at that third path. Three answers to one question; the script's answer is
the one that was obeyed.

The skill also discards the 76 retrospective questions in
`session-retrospection.md`, compressing them into a single step-3 sentence
("Examine workflow ordering, scripts, skills, …"). The question bank was the
most valuable part of that source document.

### 3.5 `python-standards` documents an invocation that produces false failures — P2

`SKILL.md` §Scripts: "Run them from this skill's directory with the project's
interpreter". `lint_docs.py --root` defaults to `"."`. Run as documented:

```
$ cd .claude/skills/python-standards && python -I scripts/lint_docs.py ../../../src
231 files, 42 errors, 5 review items      ← 42 "missing file docs/*.md", all false
```

Run from the repository root:

```
$ python -I .claude/skills/python-standards/scripts/lint_docs.py src
231 files, 0 errors, 5 review items
```

`--root` is not mentioned anywhere in `SKILL.md`. An agent following the skill
literally gets 42 fabricated errors with no way to tell they are fabricated.

### 3.6 Per-branch verification is hand-written throwaway code — P1

`.local/claude/branches/__completed__/code-standardization/verify-scope.ps1`
is 269 lines of PowerShell written for one branch. It contains:

- A hardcoded tree SHA (`8bfa45a`) used for the file inventory.
- A hardcoded patch hash (`8dd41560…`) whitelisting one known unstaged diff.
- Three Python programs embedded as here-strings: a missing-test-docstring
  census (line 166), an `ast.dump` equality comparison (line 219), and an
  `ast.Assert` inventory comparison (line 238). The second duplicates
  `astcheck.py`, which the same script also calls at line 252.
- Paths to `.agents/skills/dev-workflow/`, `.agents/skills/python-layout/` and
  `.agents/skills/docstring-writing/`, at lines 13, 151, 215, 216 and 252 —
  **all three skills deleted in `220c6b0`**, and `.agents/` itself no longer
  exists. The script cannot run today.

This is the clearest Agent→Code conversion in the repository: the generic parts
(resolve scope, assert no out-of-scope edits, run a gate set, log each result,
aggregate exit codes) are branch-independent; only the scope definition and the
gate list vary.

### 3.7 Stale worktrees and stale cross-references — P2

`git worktree list` shows five worktrees in `%TEMP%` (`cs-5c`, `cs-5d`, `cs-6b`,
`cs-6d`, `cs-8a`) for a branch whose record is already filed under
`__completed__/`. Nothing removed them. Nothing in the infrastructure knows they
exist.

Dead references found by inspection, with no check that would have caught any:

| Reference | In | Target |
|---|---|---|
| `.agents/skills/dev-workflow/scripts/check_proposal.py` | `verify-scope.ps1`, `progress.md` | deleted `220c6b0` |
| `.agents/skills/python-layout/SKILL.md:68-80` | `proposal.md` §3 | deleted `220c6b0` |
| `.agents/skills/import-organizing/SKILL.md:158-167` | `proposal.md` §3 | deleted `220c6b0` |
| `references/retrospective-template.md` | `agent-retrospective/SKILL.md` | wrong directory |
| `docs/reference/testing.md` | `.github/workflows/ci.yml` header | actual: `docs/testing.md` |
| `.local/branches/<branch>/` | retired `dev-workflow` | actual: `.local/claude/branches/` |

### 3.8 No project-level settings, and the global default is auto-approve — P1

There is no `.claude/settings.json`. `~/.claude/settings.json` sets
`permissions.defaultMode: "auto"`.

Two consequences specific to this repository:

- `pytest tests/integration` **spends the owner's Scrydex API credits**. CI is
  carefully built so it cannot, and `pyproject.toml` declares a `credits(n)`
  marker and a `--credits N` collection guard. None of that stops an agent in
  auto mode from running the live suite directly. The protection is documented
  prose, not a permission rule.
- `scrydex.db` is 1.7 GB and `.env` holds the API key. Neither is protected by
  a deny rule; both are only `.gitignore`d, which governs commits, not reads
  or writes.

### 3.9 Script self-checks are never run — P2

Six `test_*.py` self-checks sit beside their scripts. `pyproject.toml` sets
`testpaths = ["tests"]`, so `pytest` never collects them. They run only when an
agent remembers — exactly the failure mode the prior retrospective recorded as
R-05.

### 3.10 Memory is one directory with one file — P2

`.claude/memory/` contains `retrospectives/` and nothing else. There is no
index, no lessons, no decision record, no improvement backlog. The one
retrospective carries three open improvements (I-01, I-02, I-03) inside its own
body; I-01 and I-02 were re-confirmed as still open during this audit by
re-running `check_skill.py --strict`. Nothing surfaces them to a new session.

### 3.10a `.claude/CLAUDE.md` has never been committed — P1

```
$ git status --porcelain .claude/CLAUDE.md
?? .claude/CLAUDE.md
$ git ls-files .claude/CLAUDE.md
(empty)
$ git check-ignore -v .claude/CLAUDE.md
(exit 1 — not ignored, simply never added)
```

The one always-loaded file in the repository is untracked. It is not ignored —
it was never added. Consequences:

- A fresh clone has **no project context at all**.
- `git worktree add` produces a checkout without it, so all five `%TEMP%` phase
  worktrees (§3.7) ran with no project instructions.
- Any check that validates it — `check_infra.py` pass 2, a CI step — would be
  validating a file that is not part of the repository.

The fix is `git add .claude/CLAUDE.md`. It is listed first in the roadmap's
Phase 0 because every proposal that treats `CLAUDE.md` as committed
infrastructure depends on it.

### 3.11 The working tree is mid-refactor — P2 (hygiene)

47 staged deletions under `.agents/skills/`, 13 unstaged deletions under
`.claude/skills/dev-workflow/`, 4 staged deletions under
`.claude/skills/skill-lifecycle/`, plus staged additions for the two new
skills. The infrastructure overhaul is being performed on top of an
uncommitted reorganization of itself. Every proposal here states whether it
assumes that reorganization is committed.

---

## 4. Workflows that exist implicitly but are not written down

1. **Phase sub-branches in temporary worktrees.** `cs-5c`, `cs-5d`, `cs-6b`,
   `cs-6d`, `cs-8a` were each a parallel phase, run in its own worktree under
   `%TEMP%`, then merged into the parent branch (`git log`: "Merge branch
   'cs-6b' into code-standardization"). The retired `dev-workflow` says to give
   each parallel agent "its own worktree and temporary branch" but never names
   the `<parent-initials>-<phase-id>` convention, where worktrees live, or who
   removes them.
2. **Proposal digest binding.** `progress.md` records SHA-256 of the approved
   `proposal.md` and `evidence.md`, and dispatch re-verifies them. Computing and
   comparing a digest is pure Code, performed by hand.
3. **Record lifecycle by directory prefix.** `__completed__/` is the real
   convention; `branch-workflow.md` proposes `complete/` + `in-progress/` +
   `backlogged/`. Four empty directories serve as the de-facto backlog.
4. **Schema-approval ledger.** `schema-approvals.json`, 253 lines, records which
   model-schema description changes the owner approved. A real approval
   mechanism, invented for one branch, with no skill or script behind it.
5. **Phase-plan abandonment.** `progress.md` states: "**Superseded on
   2026-12-19.** Rows 7d through 12c were completed as one mechanical sweep
   rather than phase by phase." 14 planned phases collapsed into one pass. The
   workflow has no procedure for re-planning mid-run, so it was done ad hoc and
   the table was deliberately left stale.

---

## 5. Operations currently performed by an agent that Code could perform

| Operation | Evidence | Target |
|---|---|---|
| Verify no edits landed outside a phase's scope | `verify-scope.ps1` | `verify_scope.py` |
| Run a branch's gate set and aggregate exit codes | `verify-scope.ps1` `Invoke-Gate` | same |
| Compare ASTs / assertion inventories before and after | 3 embedded here-strings | reuse `astcheck.py` |
| Compute and compare proposal digests | `progress.md`, by hand | `verify_scope.py --proposal` |
| Resolve the retrospective's output path | 3 conflicting authorities | already in `collect_evidence.py`; make it sole |
| Validate `.claude/` cross-references | 6 dead references found by hand | `check_infra.py` |
| Reconcile stale worktrees against merged branches | 5 orphans | `branch_state.py` |
| Run the 5 standards checkers after an edit | agent discretion | hook + CI |
| Run the 6 script self-checks | agent discretion | pytest path or CI |
| Surface open improvement items to a new session | nothing does | `memory/index.md` + check |

---

## 6. Ideas in the source documents that should NOT be implemented as written

- ~~**`.claude/rules/` + `.claude/standards/` as new parallel trees**~~
  **CORRECTED 2026-12-19.** This finding said `python-standards/references/` was
  already the standards library and a `rules/` tree would split authority. The
  first half is true; the conclusion was wrong. `.claude/rules/` is documented
  harness behaviour (`code.claude.com/docs/en/claude-directory.md`) with native
  `paths:` path-scoping at both project and user scope, and the owner's
  `project-agnostic-infrastructure.md` asks for a *relocation*, not a
  duplication. See `rules-domain-extraction`. **Still declined:** a *parallel*
  `standards/` tree beside `rules/`, because load tier is frontmatter, not a
  directory.
- **`read_rule.py` with a generated section index, stable section identifiers,
  dependency graphs and path-based rule discovery** (`agent-rules.md`). Four
  mechanisms for a problem a 10-row routing table solves today. See
  `progressive-rule-retrieval/proposal.md` — recommended **defer**, with the one
  measurable sub-problem isolated.
- **Five execution-specialized agents** (explorer / researcher / planner /
  implementer / reviewer, `agent-vs-skills.md`). The harness already ships
  `Explore`, `Plan` and `general-purpose`, and `agent-orchestration` already
  says to prefer built-ins. The document itself concludes "Prefer built-in
  agents where they satisfy the execution requirements."
- **A four-subtree memory architecture** (`memory-management.md`:
  `retrospectives/sessions|branches`, `lessons/{codebase,workflow,tooling,context}`,
  `improvements/{backlog,in-progress,complete}`,
  `decisions/{architecture,owner-preferences,agent-infrastructure}`). Eleven
  directories and twelve files for a store holding one document. Build the two
  with content now; add the rest when volume justifies them.

---

## 7. Preserve / improve / consolidate / replace / remove

| Component | Verdict |
|---|---|
| `python-standards` skill and references | **Preserve.** Fix only the documented invocation (3.5). |
| `python-standards` checkers | **Improve.** Wire into CI and a hook. |
| `agent-skills` skill | **Preserve.** Extend `check_skill.py` into `check_infra.py`. |
| `agent-orchestration` skill | **Preserve** unchanged. |
| `agent-retrospective` skill | **Improve.** Single-source the path; restore the question bank. |
| `code-simplification` skill | **Remove.** Superseded by two installed plugins. |
| `CLAUDE.md` | **Commit first** — it is untracked (§3.10a) — then **replace**: keep §5–6, drop the plugin copy, add the missing facts. |
| Retired `dev-workflow` skill | **Replace** with a repaired `branch-workflow`. |
| `verify-scope.ps1` | **Replace** with a reusable `verify_scope.py`. |
| Branch record format | **Preserve.** Formalize the lifecycle around it. |
| `.claude/memory/` | **Improve.** Add an index and a decision record; nothing more yet. |
| `agent-rules.md` / `skills-vs-rules.md` proposals | **Consolidate** into existing skills; do not build new trees. |
| `.local/claude/old-skills/`, `.local/skill-ideas/legacy/` | **Remove** after confirming git holds the history. |
| 4 empty branch directories | **Consolidate** into a named backlog. |
| 5 stale worktrees | **Remove**, and add a check that notices next time. |
