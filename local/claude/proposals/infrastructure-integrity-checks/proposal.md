# Infrastructure Integrity Checks

## 1. Overview

**Implement** `check_infra.py` in the `agent-skills` skill: a repository-scoped
checker that runs `check_skill.py` over every skill and adds the cross-boundary
validations `check_skill.py` cannot perform — references from one skill to
another, references from `.claude/` into the repository, and references from
branch records into `.claude/`. **Wire** it into CI as one step and into the
`PostToolUse` hook for edits under `.claude/`. **Fix** the three findings it
currently reports.

**Problem solved.** The agent infrastructure has no verification of itself. A
`[FAIL]` sits in `agent-retrospective` today. Six dead cross-file references
were found by hand during this audit. The prior retrospective's own improvement
items I-01 and I-02 are still open, and the session that wrote them shipped a
new defect into the skill it was reviewing.

**Why necessary.** `agent-skills` already states the rules — single authority,
no stale paths, scripts ship self-checks. Rules that nothing evaluates are the
exact failure mode the whole overhaul is meant to remove. The checker that
would catch these is already written; it is simply never run, and its reach
stops at the skill directory boundary.

## 2. Current state

`check_skill.py` (282 lines, with `test_check_skill.py` beside it) validates,
per skill directory: frontmatter keys and syntax, `name` ↔ directory match,
description length, allowed top-level files and directories, bundled-resource
references, relative links, shebangs, and `test_` siblings for rule-encoding
scripts.

It is invoked by nothing. Not by CI, not by a hook, not by pytest
(`testpaths = ["tests"]` excludes `.claude/`).

Run across all five skills during this audit:

```
agent-orchestration   [OK]
agent-retrospective   [FAIL] references missing file: 'references/retrospective-template.md'
agent-skills          [OK]
code-simplification   [WARN] Non-standard top-level directory 'examples/'
python-standards      [WARN] 4 scripts missing '#!' shebang
```

What it cannot see — because every one of these crosses a directory it does not
read (full table in `notes.md`):

- `agent-retrospective/SKILL.md` citing a template in the wrong subdirectory
  **is** caught. Three *competing* authorities for the output path is not.
- `.local/claude/branches/*/proposal.md` citing
  `.agents/skills/python-layout/SKILL.md:68-80`, deleted in `220c6b0`.
- `verify-scope.ps1` calling three scripts that no longer exist.
- `ci.yml` citing `docs/reference/testing.md`; the file is `docs/testing.md`.

**Limitations of the present arrangement:** the only enforcement is an agent
choosing to run the checker. The prior retrospective proves that works when
remembered (it found R-03, R-04 and R-05 that way) and fails when not (I-01 and
I-02 remained, and a new `[FAIL]` shipped).

Evidence: `audit.md` §3.4, §3.7, §3.9; `notes.md`.

## 3. Proposed solution

### `check_infra.py` — one script, three passes

Lives at `.claude/skills/agent-skills/scripts/check_infra.py`, stdlib only,
beside the checker it wraps.

```
python .claude/skills/agent-skills/scripts/check_infra.py [--strict] [--fix-shebangs]
```

| Pass | Checks | Why code |
|---|---|---|
| **1. Per-skill** | Invokes `check_skill.py` on every directory under `.claude/skills/`, aggregating exit codes | Reuse, not reimplementation. Zero new validation logic |
| **2. Cross-reference** | Every `path/like/this.md`, `path/like/this.py` and `<skill>/...` token appearing in any `.claude/**/*.md` resolves to an existing file, relative to the repository root or the citing skill | Path existence is decidable |
| **3. Registry** | Every skill named in another skill's prose exists under `.claude/skills/`; every script named in a `SKILL.md` §Scripts table exists and is executable; `settings.json` parses as JSON and its referenced hook commands exist | The three facts most likely to rot after a rename |

A fourth pass is **deliberately excluded**: validating references *out of*
`.local/claude/branches/` into `.claude/`. Branch records are historical
documents; a completed record citing a since-deleted path is accurate about the
past. Instead, pass 3 reports them under a separate `[STALE]` label that never
fails the build, so an active branch's record can be noticed without rewriting
history. `--strict` does not promote `[STALE]`.

### Wiring

- **CI**: one step after Lint, named `Infrastructure`. Non-blocking at first
  (see §6 step 5), promoted to blocking once the three current findings are
  cleared.
- **Hook**: `PostToolUse` on `Write|Edit` matching `.claude/**`, running
  `check_infra.py` on the affected skill only. Registered in the `hooks` block
  that `project-settings-and-permissions` creates.
- **pytest**: the six orphan `test_*.py` self-checks (`audit.md` §3.9) are
  collected by adding a second CI invocation —
  `pytest .claude/skills --import-mode=importlib` — rather than by widening
  `testpaths`, which would pull skill scripts into the coverage-gated unit run
  and distort the 97% ratchet.

### Components

| Component | Change |
|---|---|
| `agent-skills/scripts/check_infra.py` | New |
| `agent-skills/scripts/test_check_infra.py` | New — required by `agent-skills` §5 |
| `agent-skills/SKILL.md` §5 | Modified: step 1 gains the repo-wide invocation |
| `agent-retrospective/SKILL.md` | Modified: fix the `references/` → `assets/` citation |
| `python-standards/scripts/*.py` ×4 | Modified: add shebangs (closes I-01) |
| `.github/workflows/ci.yml` | Modified: two steps added |
| `.claude/settings.json` | Modified: one hook entry appended |
| `check_skill.py` | **Unchanged.** Wrapped, not altered |

## 4. Expected improvements

**Measurable:**

- The current `[FAIL]` and 5 `[WARN]`s go to zero, verifiable by exit code.
- Six dead cross-references become one command's output instead of one audit's
  manual inspection. The audit took several minutes of grep and `git ls-tree`;
  the script takes one invocation. (Elapsed-time comparison: unmeasured.)
- A regression in any of the above fails CI rather than shipping.

**Anticipated:**

- *Reliability:* the class of defect "a skill cites a file that moved" becomes
  impossible to commit rather than merely discouraged.
- *Maintainability:* renaming a skill becomes a verifiable operation. The
  `.agents/` → `.claude/` move produced three dead references precisely because
  nothing checked.
- *Owner intervention:* defects found by code are not defects the owner finds
  in review.

**Explicitly not claimed:** no token reduction (the script runs outside the
agent's context), no improvement to what skills *say* — only to whether what
they say resolves.

## 5. Executor mapping

| Step | Executor | Note |
|---|---|---|
| Decide what constitutes a reference worth resolving | **Agent** | One-time design judgment |
| Enumerate skills, scripts, references, links | **Code** | Directory walk |
| Resolve each path | **Code** | `Path.exists()` |
| Distinguish a stale historical citation from a live broken one | **Code** | By directory: `.claude/` fails, `.local/claude/branches/__completed__/` reports |
| Judge whether two skills contradict each other | **Agent** | Not decidable; stays in `agent-skills` §4 checklist |
| Decide whether a `[WARN]` is acceptable | **Agent**, escalating to **Owner** for policy | I-02 (`examples/`) is an Owner decision, not a checker verdict |
| Fix a broken reference | **Agent** | The correct target requires knowing intent |

**Converted to deterministic:** path resolution across the entire `.claude/`
tree, and the decision to run the check at all. Both were agent discretion;
both become unconditional.

**Must stay probabilistic:** judging contradiction, redundancy, trigger
collision and instruction necessity — `agent-skills` §4's twelve-item checklist
is all judgment and none of it is scriptable. This proposal does not touch it.

## 6. Implementation plan

**Additions:** `check_infra.py`, `test_check_infra.py`, two CI steps, one hook
entry.

**Modifications:** `agent-retrospective/SKILL.md` (one path), four
`python-standards` script headers (one line each), `agent-skills/SKILL.md` §5
step 1, `ci.yml`, `settings.json`.

**Removals:** none. (`code-simplification`'s WARN is cleared by
`skill-inventory-cleanup`, not here.)

**Steps — each independently verifiable:**

| # | Deliverable | Verify |
|---|---|---|
| 1 | Fix `agent-retrospective`'s template citation | `check_skill.py agent-retrospective --strict` → `[OK]` |
| 2 | Add shebangs to four `python-standards` scripts (closes I-01) | `check_skill.py python-standards --strict` → `[OK]` |
| 3 | `check_infra.py` pass 1 (wrap `check_skill.py`) | Reproduces the five per-skill results in one invocation |
| 4 | `check_infra.py` passes 2–3 + `test_check_infra.py` | Self-check asserts each rule fires on a broken fixture and stays quiet on a good one |
| 5 | CI step, non-blocking (`continue-on-error`) | Appears in a CI run's output |
| 6 | Clear every finding; make the step blocking | CI red on a deliberately broken reference, green after revert |
| 7 | `pytest .claude/skills` CI step | The six self-checks are collected and pass |
| 8 | `PostToolUse` hook entry | Editing a `SKILL.md` to cite a missing file produces hook output |

Steps 1 and 2 ship independently and are worth doing even if nothing else here
is approved.

**Migration:** none. No consumer depends on the current unchecked state.

**Testing:** `test_check_infra.py` is mandatory under `agent-skills` §5 — a
skill whose scripts encode rules ships a self-check asserting each rule fires on
a fixture that breaks it. Step 6's deliberate-break test is the integration
check.

**Documentation:** `agent-skills/SKILL.md` §5 step 1 gains the repository-wide
invocation. `check_infra.py --help` carries the rest. No new reference file —
the script's behaviour is its documentation, per `agent-skills`'
"deterministic logic in scripts, not prose".

## 7. Dependencies

- **Depends on** `project-settings-and-permissions` for the `hooks` block —
  **only for step 8**. Steps 1–7 are independent.
- **Shares** `.github/workflows/ci.yml` with `standards-enforcement-automation`.
  Both append a step; implement whichever comes first, then the second appends.
  They must not both rewrite the file.
- **Related, not dependent:** `skill-inventory-cleanup` removes
  `code-simplification`, clearing one WARN. Order is irrelevant.
- **Related:** `branch-workflow-restoration` adds a skill with four scripts; this
  checker validates it on arrival. Implementing this first means the restored
  skill ships verified.
- **Conflicts:** none.
- **Platform:** hook event names and matcher syntax are harness-defined; read
  the `update-config` skill rather than guessing.

## 8. Alternatives and trade-offs

| Alternative | Why not |
|---|---|
| Extend `check_skill.py` instead of wrapping it | It takes one skill directory as its contract and `test_check_skill.py` pins that. Cross-skill checks need a repository root. Wrapping keeps both contracts clean |
| A general markdown link checker (off-the-shelf) | Adds a dependency for a repository whose own rule is stdlib-only checkers; would also flood on `docs/` and the branch records, neither of which is in scope |
| Widen `testpaths` to collect the self-checks | Pulls skill scripts into the coverage-gated unit run and distorts the 97% ratchet. A separate pytest invocation is one extra CI line and no coupling |
| Hook only, no CI step | A hook fires on edits made through the harness. A hand edit, a merge, or a rename done with `git mv` never triggers it |
| CI only, no hook | Correct but slow: the agent learns at push time instead of edit time |
| Keep running the checker by hand | This is today. It produced one `[FAIL]` in the committed tree and two unresolved improvement items |

**Costs and risks:**

- **False positives on prose.** Pass 2 scans prose for path-shaped tokens. A
  sentence mentioning `references/foo.md` as an example, not a citation, would
  be flagged. Mitigation: start with `[WARN]` for pass 2 and promote to
  `[FAIL]` only after one clean run across the existing tree proves the rate is
  zero. This is the main reason step 5 lands non-blocking.
- **Checker rot.** The checker is now infrastructure too. `test_check_infra.py`
  and the fact that it checks itself (pass 1 includes `agent-skills`) cover it.
- **Scope creep.** The temptation is to validate semantics. §5 names that as
  Agent work and this proposal does not pursue it.

**Improving existing infrastructure instead?** That is precisely the approach:
pass 1 is a wrapper around the existing checker, adding nothing. Only passes 2
and 3 are new, and both address defects found by hand in this audit.

## 9. Acceptance criteria

1. `python check_infra.py --strict` exits 0 on the repository.
2. `check_skill.py <each skill> --strict` exits 0 for all skills (modulo
   `code-simplification`, which `skill-inventory-cleanup` removes; if that
   proposal is rejected, I-02 must be resolved by an Owner decision instead).
3. `test_check_infra.py` passes, and asserts at least one firing fixture and one
   quiet fixture per rule.
4. Deliberately breaking a reference in any `SKILL.md` turns CI red; reverting
   turns it green.
5. `pytest .claude/skills --import-mode=importlib` collects and passes all six
   existing self-checks: 4 under `python-standards`, 1 under `agent-skills`,
   1 under `agent-retrospective`.
6. The six dead references in `audit.md` §3.7 are either fixed or reported as
   `[STALE]` with a stated reason.
7. Editing a `SKILL.md` through the harness triggers the hook and surfaces its
   output.

All seven are deterministic. Criterion 4 is the one that proves the mechanism
rather than the current state.

## 10. Priority and effort

| Dimension | Assessment |
|---|---|
| Impact | **High** — converts the project's own stated skill rules from advisory to enforced, and closes a live `[FAIL]` |
| Complexity | **Low-moderate** — pass 1 is a subprocess loop; passes 2–3 are a regex walk and `Path.exists()`. The judgment is in what counts as a reference |
| Effort | Steps 1–2: minutes. Steps 3–4: a few hours. Steps 5–8: under an hour |
| Maintenance | **Low**, with one real cost: the false-positive rate of pass 2 needs watching for the first few skills added after it lands |
| Risk | **Low.** Worst case is a noisy warning; nothing it does is destructive |
| Priority | **P1.** Steps 1–2 are **P0 quick wins** — a committed `[FAIL]` and a deferred improvement item, both fixable in minutes |

## 11. Owner decisions

| # | Decision | Type | Recommendation |
|---|---|---|---|
| D-1 | Should pass 2 (prose path references) fail CI, or only warn? | Architectural | **Warn first, fail after one clean sweep.** The false-positive rate is unknown and a noisy blocking gate gets disabled |
| D-2 | `examples/` in `code-simplification` — allow the directory, or remove the skill? (prior retrospective I-02) | Architectural | **Remove the skill** — see `skill-inventory-cleanup`. Widening `ALLOWED_TOP_LEVEL_DIRS` to accommodate one skill that should not exist is the wrong fix |
| D-3 | Add shebangs to the four import-only scripts, or exempt them in the checker? (I-01) | Implementation | **Add the shebangs.** One line each, and it keeps the checker's rule unconditional. The exemption would need a mechanism to express it |
| D-4 | Should stale references in completed branch records be fixed, or left as accurate history? | Workflow preference | **Left, reported as `[STALE]`.** A completed record describing the tree as it was is not wrong. Only live branches' records need fixing |

D-3 is answerable now and closes I-01 immediately. D-1 shapes step 5.

### 11a. Owner answers
D-1 - Use Recommendation
D-2 - Move to referances instead
D-3 - Use Recommendation
D-4 - Left as is

## 12. References

**Source documents**

- `.local/claude/agent-rules.md` §Implementation Ideas — "Validate references
  between skills and rules"
- `.local/claude/skills-vs-rules.md` §Open Questions — "How should rules, skills
  and scripts be tested for consistency?"
- `.local/claude/skill-update.md` — reviewing and testing skills

**Codebase**

- `.claude/skills/agent-skills/scripts/check_skill.py` — wrapped by pass 1
- `.claude/skills/agent-skills/scripts/test_check_skill.py` — the self-check
  pattern to follow
- `.claude/skills/agent-skills/SKILL.md` §4, §5 — the judgment checklist this
  proposal does *not* automate, and the testing step it extends
- `.claude/memory/retrospectives/code-standardization.md` — R-03, R-04, R-05
  (found by the checker), I-01, I-02 (still open)
- `pyproject.toml` `testpaths` — why the self-checks are not collected
- `.github/workflows/ci.yml` — the shared file

**Related proposals**

- `project-settings-and-permissions` — provides the `hooks` block (step 8 only)
- `standards-enforcement-automation` — shares `ci.yml`; checks `src/`, not `.claude/`
- `skill-inventory-cleanup` — resolves D-2
- `memory-and-retrospection` — fixes the retrospective path contradiction this
  checker cannot see

**Supporting evidence** — `audit.md` §3.4, §3.7, §3.9, §5; `notes.md`.
