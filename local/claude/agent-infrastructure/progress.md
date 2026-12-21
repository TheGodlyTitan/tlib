# Agent infrastructure upgrade progress

**Resume at Phase 1.** The work order is [`.local/PROMPT.md`](../../../PROMPT.md);
the specification is [`.local/claude/proposals/`](../../proposals/index.md).
Phases are [`roadmap.md`](../../proposals/roadmap.md)'s, and its gates are
authoritative.

Branch `agent-infrastructure`, cut from `code-standardization` at `f660338`.

## Phase status

| Phase | State | Gate | Commit |
| --- | --- | --- | --- |
| [0. Quick wins](../../proposals/roadmap.md#phase-0--quick-wins-hours-no-dependencies) | done (1 item blocked) | `check_skill.py --strict` `[OK]` on all 4 skills | `7b676bc` |
| [1. Foundations](../../proposals/roadmap.md#phase-1--foundations-enforcement-layers-0-and-3) | done | `check_infra.py --strict` exit 0; `Standards` passes its 3 blocking checkers; break→red, revert→green | `f71a347` |
| [2. Rules](../../proposals/roadmap.md#phase-2--rules-then-the-development-workflow) | pending | 4 domains in `.claude/rules/`; `git diff -M` renames only | — |
| [3. Workflow](../../proposals/roadmap.md#phase-3--the-development-workflow-the-largest-gap) | blocked | a real branch runs end to end | — |
| [4. Context and the loop](../../proposals/roadmap.md#phase-4--context-and-the-improvement-loop) | pending | `CLAUDE.md` < 55 lines; `check_memory.py` green | — |
| [5. `docs.md` split](../../proposals/roadmap.md#phase-5--deferred-conditional-and-gated-on-a-second-project) | pending | lossless outside the routing table | — |

Use ready, active, blocked, done or pending.

---

## Preconditions

All three of `PROMPT.md` §3, done before branching.

| # | Precondition | Result |
| --- | --- | --- |
| 1 | Commit the in-flight reorganization, dev-workflow content preserved | `f660338`, 237 files. All 13 files verified byte-identical at `.local/claude/old-skills/dev-workflow/` by `git hash-object` against `HEAD:.claude/skills/dev-workflow/*` |
| 2 | `git add .claude/CLAUDE.md` | `git ls-files .claude/CLAUDE.md` → `.claude/CLAUDE.md` |
| 3 | `git switch -c agent-infrastructure` | branch created off `code-standardization` |

**Deviation (precondition 1).** `PROMPT.md` describes the uncommitted set as
"~47 staged deletions under `.agents/skills/`, 13 unstaged, and staged additions
for two skills". The actual set was **237 files**: that reorganization *plus* an
uncommitted `code-standardization` sweep across `src/`, `tests/` and `examples/`
(relative intra-package imports, grouped import blocks, layout and docstrings).
Committed as one change set per `PROMPT.md`, with a message naming both threads.
Nothing was discarded.

**Also preserved beyond the work order.** `.agents/skills/dev-workflow/` held two
assets the `.claude/` copy did not — `final-prompt-template.md` and
`phase-prompt-template.md`. Both were being deleted by the same commit, so both
were extracted from `HEAD` into `.local/claude/old-skills/dev-workflow/assets/`.
Phase 3 therefore has all 15 source files, not 13.

---

## Phase 0 — quick wins

**State: done**, with one item blocked on a permission the session does not hold.

| # | Fix | Verify | Result |
| --- | --- | --- | --- |
| 1 | `git add .claude/CLAUDE.md` | `git ls-files .claude/CLAUDE.md` non-empty | **done** — precondition 2 |
| 2 | Remove `.claude/skills/code-simplification/` | one fewer WARN in the sweep | **done** — `examples/` WARN gone |
| 3 | `agent-retrospective` template path `references/` → `assets/` | `check_skill.py --strict` → `[OK]` | **done** — a committed `[FAIL]` closed |
| 4 | Shebangs on four `python-standards` scripts | `check_skill.py --strict` → `[OK]` | **done** — closes I-01 |
| 5 | `python-standards/SKILL.md` §Scripts: root-relative invocation, `--root` documented | each printed command gives the true result | **done** — see below |
| 6 | Remove the 5 orphaned worktrees | `git worktree list` shows one entry | **BLOCKED** — see Blockers |
| 7 | Single-source the retrospective output path | `grep '\.agent/'` returns nothing | **done** — closes part of I-03's cause |

### Gate — `check_skill.py --strict` across every skill

```
### .claude/skills/agent-orchestration/ -> exit=0
[OK] Skill and packaging passed validation.
### .claude/skills/agent-retrospective/ -> exit=0
[OK] Skill and packaging passed validation.
### .claude/skills/agent-skills/ -> exit=0
[OK] Skill and packaging passed validation.
### .claude/skills/python-standards/ -> exit=0
[OK] Skill and packaging passed validation.
=== OVERALL fail=0 ===
```

Baseline before the phase, for comparison:

```
agent-retrospective  [FAIL] SKILL.md references missing file: 'references/retrospective-template.md'
code-simplification  [WARN] Non-standard top-level directory 'examples/'
python-standards     [WARN] Script 'scripts/astcheck.py' is missing a '#!' shebang line
                     [WARN] scripts/pkgindex.py, scripts/ranges.py, scripts/rep.py — same
```

### Fix 5 evidence

Before, run as documented from the skill's own directory — **all four commands
fail**, not the 42 fabricated errors `audit.md` reports (see Corrections):

```
python scripts/check_style.py src tests          exit=2  no such path: src, tests
python scripts/check_naming.py src/scrydex       exit=1  ...\src\scrydex is not a package (no __init__.py)
python scripts/check_imports.py src --root ...   exit=2  ...\src\scrydex is not a package
python -I scripts/lint_docs.py src               exit=0  not found: src / 0 files, 0 errors
```

After, run verbatim from the repository root as the corrected §Scripts prints
them:

```
check_style   299 files, 0 errors, 105 warnings (limit 88, target 80)
check_naming  scrydex: 231 module(s) scanned — 0 error(s), 0 warning(s).
check_imports 14 violation(s)
lint_docs     231 files, 0 errors, 5 review items (doc limit 79)
```

`check_imports`' 14 are the retained exceptions named in `PROMPT.md` §8 and are
not to be fixed. The 105 `wide-line` warnings stay advisory (#3 D-4).

### Self-checks re-run after the shebang insertion

```
.claude/skills/python-standards/scripts   22 passed
.claude/skills/agent-skills/scripts       OK: all rules fire on breaking fixtures and stay quiet on valid ones.
.claude/skills/agent-retrospective/scripts  OK: all rules fire on breaking fixtures and stay quiet on valid ones.
```

### Independent review of Phase 0

Fresh subagent, no inherited context, sonnet, dispatched after the gate passed
and before the commit (`PROMPT.md` §5). It re-ran every command itself.

- Claims 1, 2, 3, 4, 5, 7: **CONFIRMED**, each with the command and output.
- Claim 6 (worktrees): **REFUTED** — `git worktree list` shows 6 entries, not 1.
  Consistent with B-1 below, not a contradiction of it.
- Phase-wide gate: **CONFIRMED** for all four skill directories.
- Diff scope: **nothing changed outside the permitted set**;
  `.claude/CLAUDE.md` correctly absent from the diff because it is already
  tracked.

Committed as `7b676bc`.

---

## Phase 1 — foundations

**State: done. Committed as `f71a347`** after the gate passed and the
independent review returned.

Final gate run, verbatim:

```
$ python .claude/skills/agent-skills/scripts/check_infra.py --strict
# Pass 1 -- per-skill (check_skill.py)      [OK] x4
# Pass 2 -- cross-reference (warn-only)     [OK] No dead cross-references found.
# Pass 3 -- registry                        [OK] Skill, script and hook registry checks passed.
# Pass 3 -- stale (never fails, D-4)        [STALE] 142 historical references in .local/claude/
[OK] Infrastructure integrity checks passed.                                    exit=0

$ check_skill.py --strict, per skill        [OK] x4
$ pytest .claude/skills/python-standards/scripts -q --import-mode=importlib     22 passed
$ test_check_skill.py / test_validate_retrospective.py / test_check_infra.py    OK x3
$ pinned check_imports comparison           IMP_COUNT=14, PASSED
$ git diff --numstat .github/workflows/ci.yml                                   51  0
$ head -21 ci.yml | md5sum  ==  git show HEAD:ci.yml | head -21 | md5sum        52e26f04...
```

The header `md5sum` matches only after `tr -d '\r'`: the working copy is CRLF
and `HEAD`'s blob is LF, a pre-existing repository-wide Windows condition
unrelated to this change. `git diff --numstat`'s zero deletions is the
authoritative proof that nothing in lines 1–21 moved.

**Deviation — #2 and #3 run sequentially, not in parallel.** `PROMPT.md` §5
lists `#2 ∥ #3` as safe because they "write disjoint files". They do not: both
append to `.github/workflows/ci.yml` and to `.claude/settings.json`'s `hooks`
block, which `roadmap.md`'s own shared-files table says outright. Two writing
agents in one working tree would lose one of those edits, and worktree isolation
is not available here because `git worktree remove` is refused (B-1), so the
cleanup would leak. Sequential costs wall-clock only.

### #1 — `project-settings-and-permissions`

Delegated to a fresh sonnet agent. §9 criteria, each re-checked by me against
the files afterwards:

| # | Criterion | Result |
| --- | --- | --- |
| 1 | `settings.json` exists and parses | `json.load` returns the dict; plain JSON, no `//` comments |
| 2 | Every `deny` operation is refused when attempted | all five refused — see premise below |
| 3 | `pytest tests/unit`, `git status`, `git worktree list`, `Read` of `src/` all succeed | `2010 passed, 2 skipped in 150.45s` |
| 4 | `.claude/settings.local.json` gitignored | `git check-ignore -v` → `.gitignore:32`, exit 0 |
| 5 | `git diff .github/workflows/ci.yml` empty | empty |
| 6 | `hooks` block exists and is valid while empty | `"hooks": {}` |

**The premise is VERIFIED. A project-level `deny` does override the user-level
`defaultMode: auto`.** This was `index.md` assumption 3, recorded as unverified
and the whole proposal's foundation. Evidence: `Read` of `.env` and of
`scrydex.db` both refused by the Read tool's permission check; `cat .env`,
`git push --dry-run` and `python -m pytest tests/integration -q` all refused by
the Bash permission layer — no prompt, no execution, while `git status`,
`git worktree list` and the full unit suite ran unprompted in the same session.
The settings also took effect immediately, with no session restart.

`scrydex.db` was probed by path matching only; the permission check refuses
before any bytes are read, so the 1.7 GB file was never opened. No credits were
spent — `pytest tests/integration` was refused, not run.

Deviations, both accepted:
- `"hooks": {}` instead of the sketch's pre-seeded `{"PostToolUse": []}`. §9
  criterion 6 asks only that the block exist and be valid. Later proposals
  append into it either way.
- The sketch's `jsonc` comments were dropped — `json.load` and the harness both
  reject `//`. The reasoning stays in the proposal.
- `settings.local.json` holds `{"env": {"PYTHON": "C:\\Python314\\python.exe"}}`.
  There is no dedicated interpreter-path key in the settings schema, so `env` is
  its schema-correct home. Verified against `sys.executable`.

Not exercised: the `Bash(*pytest*-m*integration*)` marker form (the path form
proved the mechanism and testing the marker form means attempting a real
credit-spending invocation), and the two `ask` rules — an `ask` prompt cannot be
observed from a non-interactive agent session.

### #2 — `infrastructure-integrity-checks`

Delegated to a fresh sonnet agent, steps 3–8 (steps 1–2 landed in Phase 0).
Delivered `check_infra.py` (303 lines, three passes, stdlib only),
`test_check_infra.py` (131 lines), one line in `agent-skills/SKILL.md` §5 step 1,
two CI steps, and the `PostToolUse` hook entry.

Re-verified by me, not taken on report:

```
$ python .claude/skills/agent-skills/scripts/check_infra.py --strict
# Pass 1 -- per-skill (check_skill.py)   [OK] x4
# Pass 2 -- cross-reference (warn-only, D-1)   [OK] No dead cross-references found.
# Pass 3 -- registry                     [OK] Skill, script and hook registry checks passed.
[OK] Infrastructure integrity checks passed.
exit=0
```

Criterion 4, the one that proves the mechanism rather than the current state,
run by me on `agent-orchestration/SKILL.md`:

```
broken   [FAIL] SKILL.md references missing file: 'references/does-not-exist.md'   exit=1
reverted git diff --stat empty                                                     exit=0
```

Both self-check invocations as CI will run them, from the repository root:

```
$ python .claude/skills/agent-skills/scripts/test_check_skill.py            exit=0
$ python .claude/skills/agent-retrospective/scripts/test_validate_retrospective.py  exit=0
$ python .claude/skills/agent-skills/scripts/test_check_infra.py            exit=0
$ python -m pytest .claude/skills/python-standards/scripts -q               22 passed
```

`ci.yml`: +23 lines appended after `Test`, header untouched, `git diff` on
lines 1–21 empty. `settings.json`: `permissions` byte-identical, one
`PostToolUse` entry added inside the existing `hooks` object, still parses.

**Sent back for two fixes** (both inside its own Components table):
1. It printed all **142** `[STALE]` lines on every run, burying the three pass
   headers — and the hook would dump all 142 into an agent's context on every
   `.claude/` edit, which is the context pollution the proposal exists to
   prevent. Now a one-line summary by default, full list behind `--stale`.
2. The hook ran the repository-wide check. §3's Wiring says "on the affected
   skill only". Scoped to the edited file's skill directory.

Deviations accepted as delivered:
- CI steps appended after `Test` rather than "after Lint" — forced by the
  append-only constraint protecting the credential header.
- `[STALE]` scope widened from `.local/claude/branches/` to also cover
  `.local/claude/old-skills/`, where two of the six known dead references live.
  Same historical-document rationale as D-4.
- The hook filter is a self-contained `python -c` one-liner rather than the
  `jq`-based idiom `update-config` shows — `jq` is not installed here.
- A real bug in the implementer's own pass-2 regex (a `\b` anchor silently
  dropping the leading `.` from dot-prefixed paths, producing a false `[FAIL]`
  against the hook entry) was found during its own verification and fixed, with
  a dot-prefixed regression fixture.

**UNVERIFIED, and not verifiable here:** that editing a `SKILL.md` through the
harness actually fires the hook. Hook registration is read at session start, and
`PROMPT.md` §4 forbids verifying a `.claude/` change by observing this session's
own behaviour. The hook's command string was extracted from the written JSON and
hand-invoked against three payloads (a `.claude/` path, a `src/` path, and a
Windows backslash path) and behaved correctly in all three. The end-to-end
trigger needs a fresh session.

**Also unverified: every claim about GitHub Actions.** CI cannot be run from
here. Criterion 4 is demonstrated against the checker the CI step invokes, which
is the available proof, not the stated one.

### #3 — `standards-enforcement-automation`

Delegated to a fresh sonnet agent. Step 1 was half-done in Phase 0; what
remained was the second defect — `riftbound` missing from the printed
`--isolated` list, which made the copied command ship a weaker `IMP005` check
than the last branch actually ran. Added; the finding count is unchanged at 14,
so the check is strictly stronger.

The `Standards` CI step as landed, with every command re-run by me:

```
check_style.py src tests examples                        312 files, 0 errors, 112 warnings   exit=0
check_naming.py src/scrydex                              231 modules, 0 errors, 0 warnings   exit=0
lint_docs.py src examples --root .                       244 files, 0 errors, 6 review items exit=0
check_imports.py src --root scrydex --isolated ... riftbound   14 violation(s)               exit=1
```

The first three block (D-1). `check_imports` is reporting-only.

Criterion 4's blocking half, proven by me on `src/scrydex/errors.py` with a
95-column line:

```
broken    312 files, 3 errors, 112 warnings   exit=1
reverted  312 files, 0 errors, 112 warnings   exit=0
residue   git status --porcelain src tests examples -> empty
```

**D-2 — the hook ships.** The measurement, on `src/scrydex/core/client.py`
(731 lines), 5 runs each:

| Checker | Range | Median |
| --- | --- | --- |
| `check_style.py <file>` | 0.187–0.229s | ~0.195s |
| `lint_docs.py <file> --root .` | 0.170–0.212s | ~0.178s |
| **Both, sequential, as the hook runs them** | **0.357–0.364s** | **~0.36s** |

Imperceptible against an agent turn, so the hook ships as the second
`PostToolUse` entry. This table is §9 criterion 6's "recorded" — the number
lives here, which is the only durable place for it, since `.claude/` holds no
measurement log and `PROMPT.md` §8 says every efficiency claim must be labelled
measured or anticipated. **Measured.**

**D-3 — `examples/` is covered, blocking.** The measurement that decided it:
`check_style.py examples` → 13 files, **0 errors**, 7 warnings;
`lint_docs.py examples --root .` → 13 files, **0 errors**, 1 review item. Zero
errors on both, so there was no migration to do and `examples/` went straight
into the blocking invocations. `ci.yml` already lints it with `ruff`.

**D-4 — not swept.** 105 `wide-line` warnings became 112 only because
`examples/` joined the scope. No checker runs with `--strict` in CI.

Deviation: the `Standards` step is appended at the end of `ci.yml` rather than
"after Lint" as §3's draft shows. Inserting after `Lint` would have displaced
#2's already-landed steps, which the append-only rule protecting the credential
header forbids.

**Sent back for two fixes:**
1. `|| true` discarded `check_imports`' exit code unconditionally, so a drift
   from 14 findings to 20 would pass CI silently. §9 criterion 5 asks for the
   count to be *pinned and compared exactly*; `|| true` is neither of its two
   options. Now pinned at 14, failing on any other number.
2. The step comment cited `evidence.md:72, progress.md:415` by bare filename.
   Both are real and both say exactly what was claimed — but they live in
   `.local/claude/branches/__completed__/code-standardization/`, and the bare
   names resolve against *this* branch's record directory, where `progress.md`
   is a different file and no `evidence.md` exists. Now written in full.

### Independent review of Phase 1

Fresh sonnet subagent, no inherited context, after the gate passed and before
the commit.

**All three roadmap Phase 1 gate items: CONFIRMED**, each re-run by the
reviewer with its own deliberately-chosen break targets (a mangled
`references/parallel.md` citation; a `self.FOO = 1` CAS001 violation), each
reverted byte-identically with an empty `git status --porcelain`.

Hard constraints, all CONFIRMED: `ci.yml` diff is a single zero-deletion hunk
`@@ -77,0 +78,44 @@` and lines 1–21 `md5sum`-identical to `HEAD`; nothing
outside the permitted set changed and `src/`, `tests/`, `examples/` are
completely clean; `settings.json` parses, has `permissions.deny` and
`permissions.ask` and exactly two `PostToolUse` entries; no `--strict` in the
`Standards` step; `settings.local.json` untracked and ignored.

Probes, all CONFIRMED: `--skill` scoping fires on the broken skill and stays
quiet on a clean sibling; `--stale` prints 142 lines where the default prints
one; and `test_check_infra.py` genuinely asserts a firing *and* a quiet fixture
for each of its eight rules plus the scoping pair — not a happy path.

**Criterion-level refutations, and their disposition:**

| Refuted | Disposition |
| --- | --- |
| #1 c1 — `settings.json` is "committed" | **Resolved by the Phase 1 commit.** Untracked only because agents were told not to commit |
| #1 c5 — `git diff ci.yml` empty | **Superseded.** Written for isolated evaluation; `roadmap.md`'s shared-files table sanctions both later proposals appending. `PROMPT.md` §7's actual requirement is that the *credential header* diff be empty, and it is — `md5sum`-verified |
| #2 c5 — `pytest .claude/skills --import-mode=importlib` collects all six | **Accepted as refuted.** Known before the work started; the reviewer added that `test_check_infra.py` fails the same way, so it is 3 errors not 2. The real CI step uses a narrower invocation that does pass all six. See O-1 |
| #3 c3 — all four checkers exit 0 | **Contradicts D-1.** `check_imports` exits 1 by design. The criterion and the owner decision disagree; the decision wins |
| #3 c5 — findings "pinned and compared exactly" | **Valid. Fixed** — see fix 1 above |
| #3 c6 — per-edit cost "measured and recorded" | **Half valid.** The reviewer resolved the citation against the wrong directory and wrongly concluded it pointed at nothing; I checked both lines and they are accurate. But the *measurement itself* was in the agent's report and in no file. Now recorded in the table above, and the citation made unambiguous |

Two observations from the review worth keeping:

**O-3 — neither `PostToolUse` hook propagates a non-zero exit.** Both wrap
`subprocess.run(...)` without checking the return code, so the hook process
always exits 0 and only its inherited stdout differs. For an advisory
surface-the-finding hook that is the intended behaviour, but it means a hook can
never block an edit. If blocking is ever wanted, exit 2 is the mechanism.

**O-4 — the standards hook does not cover `check_naming.py`.** This is #3 §3's
explicit design (`check_naming` and `check_imports` reason about package
geometry, so a single-file invocation is meaningless or misleading) and is
correct, not a defect. The consequence to know: a naming violation in a file the
hook covers is caught only by CI's `Standards` step, one layer later.

---

## Blockers

**B-1 — `git worktree remove` is refused by the permission layer.** Phase 0
fix 6. Every attempt, single or looped, returns *"Permission for this action was
denied by the Claude Code auto mode classifier."* Working around it (`rm -rf` +
`git worktree prune`) would defeat the intent of the denial, so it was not
attempted.

State established before the attempt, so the owner can act on it in one command:

| Worktree | Branch tip | Merged into `code-standardization` | Dirty files |
| --- | --- | --- | --- |
| `%TEMP%\cs-5c` | `b44f21d` | yes | 0 |
| `%TEMP%\cs-5d` | `a3f7314` | yes | 0 |
| `%TEMP%\cs-6b` | `08847f7` | yes | 0 |
| `%TEMP%\cs-6d` | `917f8e7` | yes | 0 |
| `%TEMP%\cs-8a` | `9c238ae` | yes | 0 |

All five are clean and fully merged; removing them loses no commit, and the
`cs-*` branch refs are deliberately left in place. Owner command:

```
git worktree remove "$env:TEMP\cs-5c"   # and cs-5d, cs-6b, cs-6d, cs-8a
```

Nothing in Phases 1, 2, 4 or 5 depends on it. `branch-workflow-restoration`
step 1 is this same fix and step 4 verifies `branch_state.py` against the
orphans *before* removal, so Phase 3 is unaffected.

**B-2 — Phase 3 is blocked on an owner question.** `branch-workflow-restoration`
D-1: was `dev-workflow` deleted deliberately, or as collateral of the
`.agents/` → `.claude/` move? `PROMPT.md` §2 requires asking before Phase 3
starts. The session is non-interactive, so the question is carried to the final
report. Default is *collateral*; if the deletion was deliberate, Phase 3 is void.

**B-3 — `PROMPT.md` §2's governing assumption is false. STOP CONDITION.**
Found while reading `infrastructure-integrity-checks` §11 to brief Phase 1.

`PROMPT.md` §2 opens: *"The owner has not answered the 55 decisions in the
proposals' §11 sections. Apply every recommended default."* **Three proposals
carry a `### 11a. Owner answers` section with the owner's own answers**, and two
of those answers contradict the defaults `PROMPT.md` §2 applied:

| Proposal | Decision | Owner's recorded answer | `PROMPT.md` §2 applied |
| --- | --- | --- | --- |
| `infrastructure-integrity-checks` | D-2 — `code-simplification`'s `examples/` | *"Move to referances instead"* — keep the skill, fix the directory | **Remove the skill** (as #7 D-1). Already done in `7b676bc` |
| `branch-workflow-restoration` | **D-1** — the question `PROMPT.md` calls blocking | *"It was removed, due to it not fitting the exact workflow I ha[d] envisioned. A updated skill that correctly intergrates it is needed."* | Assumed **collateral**; and `PROMPT.md` says deliberate ⇒ Phase 3 void |
| `branch-workflow-restoration` | D-3 — record layout | *"I would prefer `completed/` and a `backlogged/`. backlogged can have empty directories."* | **Keep `__completed__/`** + a `BACKLOG.md` |
| `infrastructure-portability` | D-1…D-7 | Recommendations, D-3 `Private` | Consistent — no conflict. Still out of scope |

`branch-workflow-restoration` D-2 (`branch-workflow`), D-4, D-5 and D-6, and
`infrastructure-integrity-checks` D-1, D-3 and D-4, all match the defaults
`PROMPT.md` applied. No other proposal has an `11a`.

**Why this stops work rather than being absorbed.** `PROMPT.md` §4 names "an
assumption proved false" as a stop condition, and §2 reserves "anything a
proposal marks as Owner authority" to the owner. Two consequences cannot be
decided here:

1. **`code-simplification` was deleted in Phase 0 against a recorded owner
   answer.** Reversible in one command from `f660338`. But the two authorities
   are answering *different* questions: the owner answered "allow the `examples/`
   directory or remove the skill?" with a third option (move it to
   `references/`), while #7 D-1 — which has no `11a` and no owner answer — asks
   whether the skill should exist at all given it duplicates an installed
   plugin. Removal subsumes the owner's fix; the owner's answer presumes the
   skill survives.
2. **Phase 3's premise is neither of `PROMPT.md`'s two branches.** The deletion
   was deliberate, which `PROMPT.md` says voids Phase 3 — but the owner's reason
   is that the skill did not fit their envisioned workflow and asks for *"a
   updated skill that correctly intergrates it"*. So Phase 3 is wanted, and
   `branch-workflow-restoration` step 2 ("restore all 13 source files
   **verbatim**") is contradicted by the same answer. What the envisioned
   workflow actually is, is not recorded anywhere in the proposals.

**Being applied without asking** (owner's answer beats `PROMPT.md`'s default,
and these are unambiguous): D-3's `completed/` + `backlogged/` layout in place
of `__completed__/` + `BACKLOG.md`, whenever Phase 3 runs.

---

## Corrections to the proposals

Numbers checked because work depended on them (`PROMPT.md` §8).

| Claim | Source | Finding |
| --- | --- | --- |
| `python-standards/SKILL.md` documents an invocation producing **42 fabricated errors** | `audit.md` §summary, index.md | **Wrong, and understated.** Run from the documented directory the commands produce 4 path errors and 0 file analysis — none of the four runs at all. The defect is real and worse than described: the printed commands are unrunnable, not merely noisy |
| Uncommitted set is ~47 + 13 files plus two skills | `PROMPT.md` §3, `index.md` assumption 1 | **Wrong.** 237 files; see Deviation above |
| `check_imports.py` reports 14 findings | `PROMPT.md` §8 | **Confirmed.** `--json` returns a 14-element list |
| 105 `wide-line` warnings | #3 D-4 | **Confirmed.** `check_style.py src tests` → 105 warnings |
| `.claude/CLAUDE.md` is 104 lines | `architecture.md` §6 | **Confirmed.** `wc -l` → 104 |
| 13 `dev-workflow` files to restore | #4 step 2 | **Confirmed for `.claude/`; 15 exist.** The `.agents/` copy had two extra assets, now preserved |
| "The owner has not answered the 55 decisions" | `PROMPT.md` §2 | **Wrong.** Three proposals carry `### 11a. Owner answers`. See B-3 |
| 6 dead references to fix or mark `[STALE]` | #2 §9 criterion 6 | **5 of 6 dispositioned, 1 cannot be.** See F-1 |

---

## Open findings for the owner

**F-1 — `ci.yml` line 3 cites `docs/reference/testing.md`, which does not
exist.** The file is at `docs/testing.md`; there is no `docs/reference/`
directory at all. It is one of the six dead references #2 criterion 6 asks to
fix or mark, and it is the only one that can be neither: it sits inside
`ci.yml` lines 1–21, which `PROMPT.md` §7 requires to have an empty `git diff`
because that block is the repository's credential guarantee. `check_infra.py`
also deliberately does not scan `.github/`. Left untouched and reported. The fix
is deleting one path segment, and it needs the owner to lift the header freeze.

---

## Observations for later phases

**O-1 — three `demo()`-style self-checks are not pytest-collectable.**
(Originally two; `test_check_infra.py` added by Phase 1 follows the same
pattern, which Phase 1's independent review confirmed.)
`agent-skills/scripts/test_check_skill.py` and
`agent-retrospective/scripts/test_validate_retrospective.py` expose `demo()`
under `__main__`, not `test_*` functions, and they import a sibling module by
bare name. `pytest` collects 0 tests from them, and collecting them from the
repository root fails with `ModuleNotFoundError`. `python-standards/scripts`,
by contrast, holds 22 real pytest tests that pass when invoked with an explicit
path. **`infrastructure-integrity-checks` step "collect the self-checks in CI"
must handle both shapes** — a bare `pytest .claude/` collects nothing useful and
a bare `pytest` from the root errors out. Hand this to that phase's implementer.

**O-2 — `testpaths = ["tests"]` in `pyproject.toml`** means any CI step that
wants the skill self-checks must name their paths explicitly.

## Checkpoint format

Copy this block for each work session. Record partial work before stopping.

### YYYY-MM-DD — session summary

- Phase and state:
- Gate command and verbatim result:
- Commit:
- Deviations:
- Blockers:
