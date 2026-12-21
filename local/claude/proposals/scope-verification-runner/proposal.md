# Scope Verification Runner

## 1. Overview

**Implement** `verify_scope.py` in the `branch-workflow` skill: a reusable,
cross-platform phase gate that takes its scope from the approved proposal,
asserts no edit landed outside it, runs the phase's declared gates in a
hermetic environment, and reports one aggregated verdict. **Replace** the
269-line per-branch PowerShell harness it generalizes. **Delete** the four
Python programs embedded in that harness as here-strings, one of which
duplicates `astcheck.py`.

**Problem solved.** Phase verification is currently throwaway code written
fresh per branch, in a language that cannot run in CI, with hardcoded SHAs and
dead script paths. The last branch's harness **cannot run today** — three of the
four skills it invokes were deleted in `220c6b0`.

**Why necessary.** This is the single clearest Agent→Code conversion in the
repository, and the evidence is that it was *already written* — badly, once,
for one branch, and thrown away. The next branch will write it again. The
generic 80% is branch-independent; only the scope and the gate list vary, and
both are already declared in the proposal.

## 2. Current state

`.local/claude/branches/__completed__/code-standardization/verify-scope.ps1`,
269 lines of PowerShell for one branch.

### What is generic in it

| What | Why generic |
|---|---|
| Assert the checkout root is the git root | Every phase |
| Collect changed files across `diff $start`, `diff --cached`, `diff`, `ls-files --others` | Every phase |
| `$outside = changed ∖ scoped; if ($outside) { throw }` | **The core gate.** Every phase |
| `Invoke-Gate`: run, log to file, capture exit code, tail N lines | Every gate, every phase |
| Aggregate exit codes; fail if any non-zero | Every phase |
| Save/restore `PYTHONPATH`, `TEMP`, `RUFF_CACHE_DIR`; **blank the API credentials** | Every phase, and a safety property |

### What is branch-specific — and already lives in the proposal

`$paths`, `$exclude`, `$expected`, `$mode`, `$module`, `$suite` per phase. The
script does not take these as arguments: it **parses them back out of
`proposal.md`** with a regex over a fenced PowerShell block, then validates each
against a hand-written pattern. Roughly 60 of the 269 lines are that parser.

### Why it is unrunnable and unmaintainable

```powershell
$selector = Join-Path $primary '.agents/skills/dev-workflow/scripts/check_proposal.py'
Invoke-Gate 'layout'     ... '.agents/skills/python-layout/scripts/check_style.py' ...
Invoke-Gate 'docs'       ... '.agents/skills/docstring-writing/scripts/lint_docs.py' ...
Invoke-Gate 'ast-review' ... '.agents/skills/docstring-writing/scripts/astcheck.py' ...
```

All four paths deleted in `220c6b0`.

```powershell
$files = @(Get-GitOutput ls-tree -r --name-only 8bfa45a -- @scopePaths | ...)
if ($patch -eq '8dd415602fe46f2624ec296ad04113d058826ec8') {
```

A tree SHA hardcoded mid-function, and a patch hash hardcoded to whitelist one
unstaged diff that existed on one day.

Three Python programs embedded as here-strings: a missing-test-docstring
census (line 166), an `ast.dump` equality comparison (line 219), and an
`ast.Assert` inventory comparison (line 238). **The second duplicates
`astcheck.py`, which the same script invokes at line 252** — both run in one
pass, for two different file modes.

### Limitations

- Cannot run (dead paths).
- Runs only on Windows, so a phase worktree on another machine cannot gate.
- Scope resolution is a bespoke regex parser over a fenced block in prose.
- AST logic exists twice: once as a script, once inline.
- Rewritten from scratch per branch, so every branch pays the cost and inherits
  none of the fixes.

Evidence: `audit.md` §3.6, §5; `notes.md`.

## 3. Proposed solution

### Interface

```
python .claude/skills/branch-workflow/scripts/verify_scope.py \
    --proposal .local/claude/branches/<branch>/proposal.md \
    --phase 5c [--phase 5d] \
    --start <commit> \
    [--dry-run] [--json] [--log-dir <dir>]
```

Phases accepted together only when the proposal marks them a parallel group —
the same rule the PowerShell version enforced, read from the roadmap's `Run`
field rather than a regex over a code fence.

### Four stages

**1. Resolve scope.** Delegate to the existing `check_proposal.py --phase <id>`
— already written, already tested by `test_checkers.py`, already the phase
selector. Read the phase's `Touches`, `Commands`, `Gate` and `Run` fields from
the assembled brief. **This deletes the 60-line bespoke parser**: the proposal's
roadmap fields become the interface, which `references/roadmap.md` already
specifies.

Scope resolves against the tree recorded in `progress.md`, supplied by
`branch_state.py` — never a literal in the script.

**2. Assert containment.** Collect changed files (committed since `--start`,
staged, unstaged, untracked) across the invoking checkout. Any path outside the
phase's resolved scope is a failure, named explicitly.

The PowerShell version's hardcoded patch-hash whitelist is **not**
reimplemented. Its purpose was to tolerate one known out-of-scope diff;
`--allow-path <path>` with a required `--allow-reason <text>`, echoed into the
log, serves the same need auditably and does not expire.

**3. Run gates hermetically.** Each `Commands` entry runs with:

- `SCRYDEX_API_KEY` and `SCRYDEX_TEAM_ID` blanked — **preserved verbatim from
  the PowerShell version.** A mis-filed live test must not bill, which is
  `ci.yml`'s guarantee reproduced locally.
- `PYTHONDONTWRITEBYTECODE=1`, a private `TEMP`, `RUFF_CACHE_DIR`, pytest
  `cache_dir` and `--basetemp`.
- stdout+stderr to `<log-dir>/<gate-name>.log`, exit code captured, last N lines
  echoed.

**4. Compare, aggregate, report.** For phases declaring behaviour preservation,
invoke `astcheck.py` — **the existing script, once**. The embedded duplicates
go. The `ast.Assert` inventory comparison, which `astcheck.py` does not do, is
added **to `astcheck.py`** as a flag rather than reimplemented here: it is
AST comparison and belongs with the AST tool. The missing-test-docstring census
moves to `lint_docs.py`, which already owns docstring presence, or is dropped —
it was a manual review aid, not a gate.

Exit 0 all-clear, 1 any gate or containment failure, 2 a resolution error.
`--json` emits the per-gate record `progress.md` needs, so the orchestrator
transcribes nothing.

### Components

| Component | Change |
|---|---|
| `branch-workflow/scripts/verify_scope.py` | **New** |
| `branch-workflow/scripts/test_verify_scope.py` | **New** — required by `agent-skills` §5 |
| `python-standards/scripts/astcheck.py` | **Modified** — `--assertions` flag |
| `python-standards/scripts/test_astcheck.py` | **New** — none exists today |
| `verify-scope.ps1` | **Removed** after the replacement is proven on the same branch |
| `check_proposal.py` | **Unchanged** — reused as the scope resolver |
| `references/roadmap.md` | **Unchanged** — its phase fields become the interface |

**Integration.** Enforcement layer 2 in `architecture.md` §4. Layer 1 (the hook)
sees one file; layer 3 (CI) sees the whole repository; neither can answer "did
this phase stay inside its approved boundary", because only the proposal knows
what the boundary is.

## 4. Expected improvements

**Measurable:**

- 269 lines of per-branch PowerShell → one reusable script. The next branch
  writes 0 lines of gate harness.
- 3 embedded Python programs → 0; `astcheck.py` invoked once instead of
  duplicated.
- 1 hardcoded tree SHA and 1 hardcoded patch hash → 0.
- 5 dead script call sites across 3 deleted skills → 0, and `check_infra.py`
  would catch the next one.
- Runs on Linux as well as Windows, so a phase worktree can gate on any machine.
  Not a CI step — see D-5; CI has no proposal and no phase.

**Anticipated:**

- *Reliability:* containment becomes unconditional. The PowerShell version
  enforced it correctly — and was abandoned, after which the last 14 phases ran
  as "one mechanical sweep" with no recorded scope check at all.
- *Verification:* `--json` makes the gate record a computed artefact instead of a
  transcription, removing a class of "reported as passing without being run"
  error that the skill explicitly warns about.
- *Owner intervention:* an out-of-scope edit surfaces at the gate, not in review.
- *Token consumption:* the orchestrator stops composing gate commands per phase.
  Magnitude unmeasured.

**Explicitly not claimed:** no change to what the gates check — the same
checkers, the same tests. Only who runs them, how reliably, and whether the
result is transcribed or computed.

## 5. Executor mapping

| Step | Executor | Note |
|---|---|---|
| Define a phase's scope and gates | **Agent**, in `proposal.md` | Design judgment |
| **Approve** that scope | **Owner** | Approval binds the proposal |
| Resolve a phase's scope from the approved proposal | **Code** — `check_proposal.py` | Already code; reused |
| Enumerate changed files across a checkout | **Code** | Was prose in `run-phases.md` step 1 |
| Decide whether a changed file is in scope | **Code** | Set difference |
| Run each gate and capture its result | **Code** | Was `Invoke-Gate` |
| Compare ASTs / assertion inventories | **Code** — `astcheck.py` | Was 2 here-strings |
| Judge whether a gate failure is a real defect | **Agent** | A failing test may be a correct test |
| Approve an out-of-scope edit | **Owner**, via `--allow-path` + reason | Was a hardcoded hash |
| Judge readability cost, intent, missed requirement | **Agent** | Never scriptable; stays in review |

**Converted to deterministic:** scope resolution, containment, gate execution,
environment hygiene, result capture, aggregation, and AST comparison. Seven
operations the harness already performed as code — but as *throwaway* code
rewritten per branch, which is the same reliability problem as not having code
at all.

**Must stay probabilistic:** interpreting a failure. `check_style.py` reporting
105 `wide-line` warnings is not a defect; a failing assertion may mean the
assertion is right and the code is wrong. The runner reports; it never judges.

**Must stay with the Owner:** the scope itself, and any exception to it. The
replacement of a hardcoded hash with `--allow-path` + `--allow-reason` is
precisely the move from "an agent silently tolerated this" to "the owner
authorized this, and it is in the log".

## 6. Implementation plan

**Additions:** `verify_scope.py`, `test_verify_scope.py`, `test_astcheck.py`.

**Modifications:** `astcheck.py` gains `--assertions`.

**Removals:** `verify-scope.ps1`, after step 5.

**Steps — independently verifiable:**

| # | Deliverable | Verify |
|---|---|---|
| 1 | `astcheck.py --assertions` + `test_astcheck.py` | Reproduces the PowerShell `$assertCheck` result on the same files |
| 2 | Scope resolution via `check_proposal.py` | For phases 5c, 5d, 6b, 6d, 8a, the resolved file list **matches the counts the PowerShell version asserted** (`$expected`) |
| 3 | Containment check | Deliberately edit an out-of-scope file: exit 1, path named. Revert: exit 0 |
| 4 | Gate runner with hermetic environment | Credentials provably blanked (a gate that reads them fails); logs written; exit codes aggregated |
| 5 | Full run against one completed phase at its recorded start commit | Same verdict as the PowerShell version recorded in `progress.md` |
| 6 | `--json` output | Fields match what `progress.md` records by hand |
| 7 | Remove `verify-scope.ps1` | Gone; `git show` retrieves it |

Step 2 is the critical equivalence test: the PowerShell version asserted an
exact expected file count per phase, which gives a free oracle for the
replacement. Step 5 is the end-to-end proof and must run against real history,
not a fixture.

**Migration.** `code-standardization`'s proposal already carries the phase
fields in its roadmap entries; step 2 tests against them. Live branches need no
change. The PowerShell script is deleted only after step 5 agrees with it.

**Testing.** `test_verify_scope.py` is mandatory: each rule (containment, gate
failure, resolution error, parallel-group eligibility, `--allow-path`) asserted
on a fixture that breaks it and one that does not, per `agent-skills` §5.
`test_astcheck.py` closes a real gap — `astcheck.py` ships with no self-check
today, which `python-standards/SKILL.md` lists as "none" in its own table.

**Documentation.** `references/run-phases.md` replaces its gate prose with the
invocation. `references/roadmap.md` is unchanged — its phase fields are already
the interface, which is the point.

## 7. Dependencies

- **Prerequisite:** `check_proposal.py` must exist at a stable path. It is
  restored by `branch-workflow-restoration`. **This proposal cannot ship before
  that one**, or it must vendor the selector — which would duplicate it.
  *Sequencing note:* `branch-workflow-restoration` in turn wants this script for
  its step 8 dry run. The resolution is to land `branch-workflow-restoration`
  steps 1–4 (restore + repair + `branch_state.py`) first, then this proposal in
  full, then that proposal's steps 5–9.
- **Depends on** `standards-enforcement-automation` step 1: the gates invoke the
  `python-standards` checkers, and the corrected root-relative invocation is
  what makes them give true results. The PowerShell version ran them from the
  repository root and was accidentally right where the skill was wrong.
- **Shares** `astcheck.py` with `python-standards`. The `--assertions` flag is
  an addition there, and its self-check is new.
- **Consumes** `branch_state.py`'s recorded scope tree.
- **Conflicts:** none.
- **Platform:** `git ls-tree`, `git diff`, `git ls-files` only. Windows and
  Linux both. No PowerShell, no shell at all — `subprocess` with argument lists.

## 8. Alternatives and trade-offs

| Alternative | Why not |
|---|---|
| Fix `verify-scope.ps1` in place | Still per-branch, still unable to run in CI, still carrying 4 embedded programs and a regex parser. Repairing a throwaway makes a maintained throwaway |
| Make it a generic PowerShell module | Cannot run on `ubuntu-latest`, and the embedded Python exists *because* PowerShell cannot do AST work |
| Rely on CI alone | CI is repository-wide and knows nothing about phase scope. "Did this phase stay inside its approved boundary" is only answerable against the proposal |
| Have the agent run the gates and report | This is the fallback whenever the phase plan is abandoned, and the last branch shows what it yields: 14 phases, one sweep, no recorded scope check |
| Take scope from CLI flags instead of the proposal | The proposal is the approved authority on scope. Flags let an agent pass a scope the owner never approved — which is the exact failure the gate exists to catch |
| A generic task runner (`just`, `make`, `nox`) | A new dependency, and none of them do containment against an approved document, which is the actual value here |

**Costs and risks:**

- **Coupling to proposal format.** The script parses the roadmap's phase fields.
  A proposal written differently fails resolution. Mitigated because
  `references/roadmap.md` already specifies those fields and
  `check_proposal.py` already validates them — the coupling exists today and is
  tested.
- **Over-generalization.** The temptation is to make it a universal gate runner.
  It must stay phase-scoped; repository-wide checks belong in CI. §3's four
  stages are the whole scope.
- **Equivalence risk.** A replacement that passes where the original failed is
  worse than no replacement. Steps 2 and 5 exist for exactly this, and step 7
  does not fire until step 5 agrees.
- **`astcheck.py` modification.** Touching a shared script used by another skill.
  Mitigated by `test_astcheck.py`, which the script has lacked from the start.

**Improving existing infrastructure instead?** Partly, and deliberately: scope
resolution reuses `check_proposal.py` unchanged, AST comparison extends
`astcheck.py` rather than reimplementing it, and the gates are the existing
checkers. Only the containment-and-aggregation layer is new — the layer that was
being rewritten per branch.

## 9. Acceptance criteria

1. `verify_scope.py` resolves scope for phases 5c, 5d, 6b, 6d and 8a of
   `code-standardization` and produces file counts matching the `$expected`
   values the PowerShell version asserted.
2. A deliberate out-of-scope edit yields exit 1 with the path named; reverting
   yields exit 0.
3. A gate whose command reads `SCRYDEX_API_KEY` fails, proving the credentials
   are blanked.
4. Per-gate logs are written and the aggregate exit code is 0 only when every
   gate is 0.
5. A full run against one completed phase at its recorded start commit reaches
   the same verdict `progress.md` records.
6. `--json` emits every field `progress.md` currently records by hand.
7. `test_verify_scope.py` passes, with a firing and a quiet fixture per rule.
8. `astcheck.py --assertions` reproduces the PowerShell `$assertCheck` result,
   and `test_astcheck.py` passes.
9. `grep -n 'ast\.dump\|ast\.parse' verify_scope.py` returns no match: AST work
   is reached only by invoking `astcheck.py`. (`check_schemas.py` compares model
   schemas rather than syntax trees and is out of scope.)
10. `verify-scope.ps1` is deleted and `git show` retrieves it.

All ten are deterministic. 1, 5 and 8 are equivalence tests against a
predecessor that recorded its own results — an unusually good oracle.

## 10. Priority and effort

| Dimension | Assessment |
|---|---|
| Impact | **High.** The best-evidenced Agent→Code conversion in the repository, and it eliminates per-branch throwaway code |
| Complexity | **Moderate.** The logic is simple — set difference and `subprocess` — but equivalence with the predecessor demands care |
| Effort | A day or two, most of it on steps 2 and 5 |
| Maintenance | **Low**, and strongly negative against the alternative of rewriting a harness per branch |
| Risk | **Moderate.** A gate runner that passes where the original failed silently weakens verification. Steps 2, 5 and 7 are the mitigation and none is optional |
| Priority | **P1**, immediately after `branch-workflow-restoration` steps 1–4. It is the gate that makes the restored workflow trustworthy |

## 11. Owner decisions

| # | Decision | Type | Recommendation |
|---|---|---|---|
| D-1 | Take scope from the proposal, or from CLI flags? | Architectural | **From the proposal.** It is the approved authority on scope; flags would let an agent gate against a boundary the owner never approved |
| D-2 | Replace the hardcoded patch-hash whitelist with `--allow-path` + required reason? | Authority | **Yes.** The hash tolerated one diff silently and invisibly. A named path with a logged reason is the same tolerance, auditably, and it does not expire |
| D-3 | Where should the `ast.Assert` inventory comparison live? | Implementation | **In `astcheck.py`, behind `--assertions`.** It is AST comparison; putting it in the gate runner would be the third place AST logic lives |
| D-4 | Keep the missing-test-docstring census at all? | Workflow preference | **Drop it from the gate.** It printed candidates for manual review and never failed anything. If it is wanted, it belongs in `lint_docs.py`, which owns docstring presence |
| D-5 | Should `verify_scope.py` ever run in CI, or stay a local phase gate? | Architectural | **Local only.** CI has no proposal and no phase. Cross-platform support is for worktrees on any machine, not for a CI step |

D-1 and D-2 shape the interface and should be answered before implementation.
D-3 to D-5 are refinements.

## 12. References

**Source documents**

- `.local/claude/branch-workflow.md` §Implementation Ideas — "Define
  verification gates"; §Principles — "Progression should be gated by evidence,
  not agent confidence"
- `.local/claude/session-retrospection.md` §Deterministic execution — "What
  operations did I perform manually that could have been scripted?"
- `.local/claude/skills-vs-rules.md` §Example — the four `[Code]` steps

**Codebase**

- `.local/claude/branches/__completed__/code-standardization/verify-scope.ps1`
  — the 269-line predecessor; dissected line-by-line in `notes.md`
- `.local/claude/old-skills/dev-workflow/scripts/check_proposal.py` — the phase
  selector, reused unchanged
- `.local/claude/old-skills/dev-workflow/references/roadmap.md` — the phase
  fields that become the interface
- `.claude/skills/python-standards/scripts/astcheck.py` — invoked once instead
  of duplicated; gains `--assertions`
- `.claude/skills/agent-orchestration/SKILL.md` §Brief, return, verify — "One
  check you can run"
- `.github/workflows/ci.yml` — the credential guarantee this reproduces locally

**Related proposals**

- `branch-workflow-restoration` — hosts this script; supplies
  `check_proposal.py` and `branch_state.py`
- `standards-enforcement-automation` — the gates this invokes, and the
  invocation fix they need
- `infrastructure-integrity-checks` — would have caught the four dead paths

**Supporting evidence** — `audit.md` §3.6, §4, §5; `notes.md`.
