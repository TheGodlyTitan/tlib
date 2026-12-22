# Standards Enforcement Automation

## 1. Overview

**Wire** the four repository-scoped `python-standards` checkers into CI as one
step, and the two file-scoped ones into a `PostToolUse` hook that runs on the
file just edited. **Fix** the invocation defect in `python-standards/SKILL.md`
that makes the documented command produce 42 fabricated errors.

**Problem solved.** The project authored five checkers encoding its own
standards, and enforcement depends entirely on an agent remembering to invoke
them — correctly, from the right directory. Nothing in CI, no hook, no test
collects any of them.

**Why necessary.** Four separate source documents say the same thing: prefer
deterministic enforcement, use hooks and CI, a standard a linter can enforce
should be enforced by the linter. The linters exist and are good. The gap is
purely wiring. It is also the cheapest available conversion of Agent work to
Code work in the repository.

## 2. Current state

Five checkers under `.claude/skills/python-standards/scripts/`, 1,741 lines
with 4 self-checks, measured from the repository root on 2026-12-19:

```
check_style.py src tests      → 299 files, 0 errors, 105 warnings
check_naming.py src/scrydex   → 231 modules, 0 errors, 0 warnings
lint_docs.py src              → 231 files, 0 errors, 5 review items
check_imports.py src ...      → 14 findings (7x IMP001 + 7x IMP003, 7 statements)
```

CI runs `ruff`, `mypy` and `pytest tests/unit`. It runs none of the above.
`pyproject.toml` `testpaths = ["tests"]` means pytest does not collect their
self-checks either.

### The checkers work, and the proof is historical

`code-standardization/proposal.md` §1 records the same tree at `6b44ed3`:
**2,829 layout errors and 169 warnings**, and 23 docs errors. The branch
brought it to 0 / 105 and 0 / 5 — by hand, across 38 planned phases, with an
agent reading each area before seeing its diagnostics.

That work is done. Nothing prevents the next 2,829 from accumulating the same
way, because nothing checks.

### The documented invocation is wrong

`SKILL.md` §Scripts: *"Run them from this skill's directory with the project's
interpreter"*, with the example `python -I scripts/lint_docs.py src`.

```
$ cd .claude/skills/python-standards && python -I scripts/lint_docs.py ../../../src
231 files, 42 errors, 5 review items        ← 42 × "missing file docs/*.md", all false

$ cd <repo root> && python -I .claude/.../lint_docs.py src
231 files, 0 errors, 5 review items
```

Cause: `lint_docs.py:198` declares `--root` with `default="."`, resolving doc
links against the CWD. `--root` is not mentioned in `SKILL.md` at all.

The consequence is worse than a wrong number. An agent that sees 42 errors it
did not cause will either edit correct docstrings to "fix" them, or learn to
disregard the checker's output.

**Limitations summarized:** enforcement is advisory; the advice is
mis-documented; the self-checks are orphaned; and the one mechanism that did
enforce these standards (a 38-phase branch) is not repeatable.

Evidence: `audit.md` §3.5, §1.2, §2; `notes.md`.

## 3. Proposed solution

### Three deliverables

**1. A CI step.** One step, after Lint, named `Standards`:

```yaml
      - name: Standards
        run: |
          python .claude/skills/python-standards/scripts/check_style.py src tests
          python .claude/skills/python-standards/scripts/check_naming.py src/scrydex
          # riftbound added: SKILL.md's printed list omits it, which weakens IMP005.
          # Reporting-only until D-5 settles the 14 retained exceptions (see below).
          python .claude/skills/python-standards/scripts/check_imports.py src \
              --root scrydex \
              --isolated pokemon lorcana mtg gundam one_piece riftbound || true
          python -I .claude/skills/python-standards/scripts/lint_docs.py src --root .
```

Run from the repository root, so `--root` is correct by construction. **No
`--strict`** — the 105 `wide-line` warnings are advisory by design (82–88
columns, under the hard limit, over the soft target) and `--strict` would fail
CI on day one for a target the standard deliberately makes advisory.

`check_imports.py` currently reports **14 findings** — seven `IMP001` and seven
`IMP003` on the same seven migration-step statements, which the
`code-standardization` branch traced to a real import cycle and **deliberately
retained as exceptions** (`evidence.md:72`, `progress.md:415`, `proposal.md` §3).
`check_imports.py` has **no suppression syntax**: the `ignore[...]` mechanism
exists only in `check_style.py` and `check_naming.py`. So this checker cannot be
made to exit 0 without either adding a suppression mechanism to it — a code
change this proposal otherwise declares out of scope — or pinning its expected
output. **Step 2 decides which, and until it does, `check_imports.py` runs in
the step as reporting-only, not as a blocking check.**

A second defect in the same command: `SKILL.md`'s printed `--isolated` list
omits `riftbound`, which `src/scrydex/riftbound/` makes a real game package.
Copying the command verbatim ships a weaker `IMP005` isolation check than the
last branch actually ran. Step 1 adds it.

**2. A `PostToolUse` hook**, on `Write|Edit` matching `src/**/*.py` and
`tests/**/*.py`, running only the two file-scoped checkers on the file just
written:

```
check_style.py <file>
lint_docs.py <file> --root <repo-root>
```

`check_naming.py` and `check_imports.py` are **excluded from the hook**: both
reason about package geometry and public surface, so a single-file invocation is
either meaningless or misleading. They stay CI-only.

**3. The documentation fix.** `SKILL.md` §Scripts: replace "Run them from this
skill's directory" with "Run them from the repository root", correct the four
example commands, and document `--root`.

### Components

| Component | Change |
|---|---|
| `.github/workflows/ci.yml` | Modified — one step added |
| `.claude/settings.json` | Modified — one `PostToolUse` entry appended |
| `python-standards/SKILL.md` §Scripts | Modified — invocation corrected, `--root` documented |
| `check_imports.py` | **Possibly modified** — only if D-5 chooses to add a suppression mechanism; otherwise unchanged and reporting-only |
| `lint_docs.py` | **Unchanged.** `--root` already exists and works; only the docs were wrong |
| The five checkers | **Unchanged** |

**Integration.** This is enforcement layers 1 and 3 of `architecture.md` §4. The
hook catches the violation in the file being written, when the fix is a
one-line edit; CI catches what a hook cannot see — a hand edit, a merge, a
rename, a cross-file consequence.

## 4. Expected improvements

**Measurable:**

- 0 → 4 checkers invoked on every push (3 blocking, `check_imports` reporting);
  0 → 2 on every in-harness Python edit.
- A deliberately-introduced layout violation fails CI. Verifiable by
  introducing one and reverting.
- The documented invocation produces 42 → 0 false errors. Verifiable by running
  the command as `SKILL.md` prints it.

**Anticipated:**

- *Reliability:* the standards become enforced rather than advisory. The
  baseline shows what the unenforced state costs — 2,829 layout errors
  accumulated before anyone measured, and a 38-phase branch to clear them.
- *Owner intervention:* violations surface at edit time rather than in review.
- *Execution time:* the hook adds one checker run per edit. `check_style.py` on
  a single file is fast; **the per-edit latency is unmeasured** and step 4
  measures it before the hook is enabled by default.
- *Token consumption:* no direct effect. Indirectly, an agent that gets a
  violation reported immediately does not spend a later turn on a review round
  about it. Unmeasured.

**Explicitly not claimed:** no improvement to code the checkers cannot see.
`SKILL.md`'s Validation checklists exist precisely because the scripts miss
things, and this proposal does not touch that.

## 5. Executor mapping

| Step | Executor | Note |
|---|---|---|
| Decide the standards | **Owner** | Already decided; `references/` records them |
| Interpret a standard for a specific line | **Agent** | Judgment — the Validation checklists |
| Detect a mechanical violation | **Code** | Already true; the scripts exist |
| **Decide whether to run the check** | **Agent today → Code** | This proposal's entire substance |
| Judge whether a warning is acceptable | **Agent** | 105 `wide-line` warnings are judgment calls, which is why no `--strict` |
| Approve a line suppression and its reason | **Agent**, escalating for a new category | `SKILL.md` requires a stated reason |
| Block a push on a violation | **Code** | CI |

**Converted to deterministic:** the invocation decision, and the invocation
itself. Note what is *not* being converted — the checkers were already code. The
probabilistic step was "did the agent remember, and did it use the right
directory". Both answers are now unconditional.

**Must stay probabilistic:** everything in the Validation checklists, every
warning triage, and the choice of whether a suppression is justified. This is
why the CI step does not use `--strict`: converting a judgment call into a hard
gate would be a regression dressed as rigour.

## 6. Implementation plan

**Additions:** one CI step; one hook entry.

**Modifications:** `SKILL.md` §Scripts; one migration source line.

**Removals:** none.

**Steps — independently verifiable:**

| # | Deliverable | Verify |
|---|---|---|
| 1 | Fix `SKILL.md` §Scripts: root-relative invocation, `--root` documented | Running each printed command verbatim from the stated directory gives the true result |
| 2 | Decide how `check_imports.py`'s 14 retained exceptions are expressed: add a suppression mechanism to the checker, or pin its expected output. Until then it is reporting-only | The chosen mechanism is implemented and the step's behaviour on those 14 findings is explicit |
| 3 | Add the CI `Standards` step | A CI run shows all four checkers, all passing |
| 4 | Measure the per-edit cost of the two file-scoped checkers | A recorded timing for one representative file |
| 5 | Add the `PostToolUse` hook entry | Editing a file with a deliberate violation surfaces the finding |
| 6 | Prove the gate: introduce a layout violation, push, confirm red, revert | CI red then green |

Steps 1 and 2 are worth shipping alone. Step 4 gates step 5: if a per-edit
checker run is slow enough to be felt, the hook is dropped and CI alone carries
the load — that is a legitimate outcome, not a failure.

**Migration:** none for `src/` — the tree already passes. `examples/` is
currently checked only by `ruff`; whether the standards checkers should cover it
is D-3.

**Testing:** step 6 is the integration test. The checkers' own self-checks
(`test_check_style.py`, `test_check_naming.py`, `test_lint_docs.py`,
`test_check_schemas.py`) already exist and are collected by the separate pytest
step that `infrastructure-integrity-checks` adds.

**Documentation:** `SKILL.md` §Scripts is corrected in step 1. The Verify
section of the new `CLAUDE.md` (`project-context-rewrite`) should list the
`Standards` step alongside the other three commands.

## 7. Dependencies

- **Depends on** `project-settings-and-permissions` for the `hooks` block —
  **steps 4–5 only**. Steps 1–3 and 6 are independent.
- **Shares** `.github/workflows/ci.yml` with `infrastructure-integrity-checks`.
  Both append a step. Whichever lands first creates the pattern; the second
  appends. Neither rewrites the file.
- **Shares** `.claude/settings.json` `hooks` array with the same proposal. Both
  append entries.
- **Coordinates with** `project-context-rewrite`: the corrected commands belong
  in the Verify section.
- **Coordinates with** `scope-verification-runner`: `verify_scope.py` invokes
  these same checkers as phase gates. Fixing the invocation in step 1 is a
  prerequisite for that script getting it right — the retired
  `verify-scope.ps1` called them from the repository root and was therefore
  accidentally correct where the skill was wrong.
- **Conflicts:** none.
- **Platform:** hook matcher syntax and whether the hook receives the edited
  file path are harness-defined. Read the `update-config` skill. If the path is
  not available to the hook, step 5 is not implementable as specified and CI
  alone carries enforcement — stated as an assumption, verified in step 5.

## 8. Alternatives and trade-offs

| Alternative | Why not |
|---|---|
| Port the checkers into `ruff` plugins | Would be ideal and is not possible: `ruff` has no plugin API, and three of the rules (alignment columns, banner form, `property-io`) are rules `ruff` actively disagrees with — `pyproject.toml` already ignores E221/E251/E272 to stop it "fixing" them |
| CI only, no hook | Correct and sufficient. The hook is the optional half, and step 4 may well kill it. This is the fallback, not a rejected option |
| Hook only, no CI | A hook fires only on harness edits. A merge, a `git mv`, or a hand edit bypasses it entirely |
| A `pre-commit` framework | A new dependency and a second configuration file for a repository with three runtime dependencies and stdlib-only checkers |
| Add `--strict` to the CI step | Fails on day one on 105 advisory warnings. The warning/error split is deliberate; honouring it is the point |
| Keep instructing the agent to run them | This is today, and the baseline is 2,829 errors |

**Costs and risks:**

- **Hook latency.** The real risk. Two checker runs on every Python edit, and
  this repository's agents edit a great deal. Step 4 measures before step 5
  commits, and dropping the hook is an acceptable answer.
- **A blocking gate that gets disabled.** If the `Standards` step is noisy it
  will be skipped. Mitigated by no `--strict` and by step 2 resolving the one
  outstanding finding *before* the step can block.
- **False confidence.** Four passing checkers do not mean compliant code —
  `SKILL.md` says so explicitly and `check_style.py` is documented as missing
  some nested calls and import forms. The checkers are a floor, not a ceiling,
  and §5 keeps the Validation checklists as Agent work.
- **Examples drift.** `ruff check` covers `examples/`; the standards checkers
  would not unless D-3 says so.

**Improving existing infrastructure instead?** This proposal is nothing but
that: zero new checkers, zero new rules, one corrected sentence and two wiring
changes. The machinery was built; only the trigger was missing.

## 9. Acceptance criteria

1. Every command printed in `python-standards/SKILL.md` §Scripts, run verbatim
   from the directory the skill names, produces the same result as the same
   check run from the repository root (specifically: `lint_docs.py` reports 0
   errors, not 42).
2. `--root` is documented in `SKILL.md`.
3. A CI run shows the `Standards` step invoking all four checkers, all exiting 0.
4. Introducing a layout violation in `src/` turns CI red; reverting turns it
   green.
5. `check_imports.py src --root scrydex --isolated ... riftbound` either exits 0
   (a suppression mechanism was added and the 7 statements carry a reason) or its
   14 expected findings are pinned and compared exactly. Either way the step's
   behaviour on them is explicit rather than incidental, and `riftbound` is in
   the `--isolated` list.
6. The per-edit cost of the two file-scoped checkers is measured and recorded.
7. *(If the hook ships)* Editing a `src/` file with a deliberate violation
   surfaces the finding without the agent invoking anything.
8. No checker runs with `--strict` in CI.

All eight are deterministic. Criterion 4 is the one that proves the mechanism;
criterion 6 is the one that decides whether criterion 7 applies.

## 10. Priority and effort

| Dimension | Assessment |
|---|---|
| Impact | **High.** Converts the repository's largest piece of bespoke tooling (1,741 lines) from advisory to enforced, and fixes a documented command that lies |
| Complexity | **Low.** One YAML step, one hook entry, one documentation correction. No new logic |
| Effort | Steps 1–2: an hour. Step 3: under an hour. Steps 4–6: an hour or two, mostly measurement |
| Maintenance | **Low.** One more CI step to keep green. The risk is noise, managed by the no-`--strict` rule |
| Risk | **Low-moderate.** Hook latency is the open question; step 4 answers it before anything is committed to |
| Priority | **P1.** Step 1 alone is a **P0 quick win** — the skill currently documents a command that produces 42 false errors, and the fix is one sentence |

## 11. Owner decisions

| # | Decision | Type | Recommendation |
|---|---|---|---|
| D-1 | Should the `Standards` CI step block a push, or only report? | Architectural | **Block for `check_style`, `check_naming` and `lint_docs`** — all three exit 0 today. **`check_imports.py` reports only** until D-5 settles how its 14 retained exceptions are expressed. A non-blocking check is a check nobody reads, but a check that cannot pass is worse |
| D-2 | Enable the `PostToolUse` hook, given an unmeasured per-edit cost? | Workflow preference | **Decide after step 4.** If a run is imperceptible, enable it; if it is felt on every edit, CI alone is sufficient and the hook is dropped without loss |
| D-3 | Should the checkers cover `examples/` as `ruff` does? | Architectural | **Yes for `check_style.py` and `lint_docs.py`**, after measuring the current violation count — `examples/` is user-facing code and `ci.yml` already lints it. Measure first; a large count means a migration task, not a gate |
| D-4 | The 105 `wide-line` warnings: leave advisory, fix, or raise the target? | Workflow preference | **Leave advisory.** The 80-column target is deliberately soft and the 88 hard limit is clean. Fixing 105 lines is a sweep with no defect behind it, and `python-standards` forbids exactly that sweep |

D-1 and D-3 shape the CI step. D-2 is answered by measurement, not opinion.

## 12. References

**Source documents**

- `.local/claude/skills-vs-rules.md` §Deterministic Enforcement — "Prefer
  deterministic enforcement over probabilistic compliance"; "Hooks should
  trigger them automatically"
- `.local/claude/agent-rules.md` §Deterministic Enforcement — "Use hooks and CI
  to automatically enforce machine-verifiable standards"
- `.local/claude/session-retrospection.md` §Rules and standards — "Could an
  existing rule be replaced with automated enforcement?"
- `.local/claude/branch-workflow.md` §Implementation Ideas — "Define
  verification gates for each implementation phase"

**Codebase**

- `.claude/skills/python-standards/scripts/` — the five checkers and four
  self-checks
- `.claude/skills/python-standards/SKILL.md` §Scripts — the invocation to fix
- `.claude/skills/python-standards/scripts/lint_docs.py:198` — `--root`,
  `default="."`
- `.github/workflows/ci.yml` — the three existing steps and the file to extend
- `pyproject.toml` `[tool.ruff.lint]` — E221/E251/E272 ignored, and why a ruff
  plugin is not an option
- `.local/claude/branches/__completed__/code-standardization/proposal.md` §1 —
  the 2,829-error baseline

**Related proposals**

- `project-settings-and-permissions` — provides the `hooks` block
- `infrastructure-integrity-checks` — shares `ci.yml` and the hook array;
  adds the pytest step that collects these checkers' self-checks
- `scope-verification-runner` — invokes these checkers as phase gates
- `project-context-rewrite` — documents the corrected commands

**Supporting evidence** — `audit.md` §3.5, §1.2, §2, §5; `notes.md`.
