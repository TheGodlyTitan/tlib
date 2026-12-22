# Notes — scope verification runner

## Source ideas

- `branch-workflow.md` §Implementation Ideas → "Define verification gates for
  each implementation phase"; "Progression should be gated by evidence, not
  agent confidence."
- `session-retrospection.md` §Deterministic execution → "What did I do that did
  not actually require intelligence? What operations did I perform manually
  that could have been scripted? Did I repeatedly construct similar commands?"
- `agent-orchestration/SKILL.md` §Brief, return, verify → "One check you can
  run. Every brief names the command or comparison that decides whether the
  return is acceptable."
- `skills-vs-rules.md` §Example — the docstring refactoring workflow, where
  steps 1, 4, 5 and 6 are all `[Code]`.

## The evidence: `verify-scope.ps1`

`.local/claude/branches/__completed__/code-standardization/verify-scope.ps1`,
269 lines, written for one branch. Dissected:

### Generic — belongs in a reusable script

| Lines | What | Why generic |
|---|---|---|
| ~110-120 | Assert the checkout root is the git root | Every phase needs it |
| ~145-160 | Collect changed files: `diff $start`, `diff --cached`, `diff`, `ls-files --others` | Every phase needs it |
| ~161 | `$outside = changed ∖ scoped; if ($outside) { throw }` | **The core gate.** Every phase needs it |
| `Invoke-Gate` | Run a command, log to a file, capture exit code, tail N lines | Every gate, every phase |
| ~end | Aggregate exit codes, fail if any non-zero | Every phase |
| env save/restore | `PYTHONPATH`, `TEMP`, `RUFF_CACHE_DIR`, blanked credentials | Every phase; the credential blanking is a safety property |

### Branch-specific — belongs in the proposal

| What | Where it should live |
|---|---|
| `$paths`, `$exclude`, `$expected`, `$mode`, `$module`, `$suite` per phase | Already in `proposal.md` — the script *parses them back out of it* |
| Which gates run | `proposal.md` §4 "Shared gates" |
| Parallel-group extra suites | `proposal.md` roadmap "Run" field |

### Defects that make it unrunnable and unmaintainable

```powershell
$selector = Join-Path $primary '.agents/skills/dev-workflow/scripts/check_proposal.py'
...
Invoke-Gate 'layout' $python (@('.agents/skills/python-layout/scripts/check_style.py', ...
Invoke-Gate 'docs'   $python (@('-I', '.agents/skills/docstring-writing/scripts/lint_docs.py'), ...
Invoke-Gate 'ast-review' $python (@('-I', '.agents/skills/docstring-writing/scripts/astcheck.py'), ...
```

All three skills were deleted in `220c6b0`, across five call sites (lines 13,
151, 215, 216, 252), and `.agents/` itself no longer exists. **The script cannot
run today.**

```powershell
$files = @(Get-GitOutput ls-tree -r --name-only 8bfa45a -- @scopePaths | ...)
```

A tree SHA hardcoded in the middle of a function.

```powershell
if ($patch -eq '8dd415602fe46f2624ec296ad04113d058826ec8') {
```

A patch hash hardcoded to whitelist one specific unstaged diff that existed on
one day.

Three Python programs embedded as PowerShell here-strings:

1. `$candidateCheck` (line 166) — census of `test_*` functions without docstrings.
2. `$tableCheck` (line 219) — `ast.dump(parse(original)) != ast.dump(parse(current))`.
3. `$assertCheck` (line 238) — compares the `ast.Assert` inventory before and after.

Separately, the `ast-review` gate (line 252) calls `astcheck.py`, which
**already does #2**.

So the script both calls `astcheck.py` and reimplements it inline, in the same
run, for two different file modes.

## Why it was written in PowerShell

Windows, and `Invoke-Gate`'s logging is genuinely convenient there. But:

- Every checker it invokes is stdlib Python with no shell dependency.
- `pyproject.toml` requires Python ≥3.12 and `.venv/Scripts/python.exe` is
  present.
- CI runs `ubuntu-latest`. A PowerShell gate runner cannot ever run in CI.
- The three embedded here-strings exist *because* PowerShell cannot do AST work.

A Python runner removes the embedding problem entirely.

## What it got right that must be preserved

```powershell
$env:SCRYDEX_API_KEY = $env:SCRYDEX_TEAM_ID = $null
```

Credentials blanked before running the gates, so a mis-filed live test cannot
bill. That is the same property `ci.yml` guarantees, implemented locally. It
must survive into the replacement.

Also: `PYTHONDONTWRITEBYTECODE=1`, a private `TEMP`, a private
`RUFF_CACHE_DIR`, a private pytest `cache_dir` and `--basetemp`. The gates run
hermetically. Worth keeping.

## Scope boundary

`verify_scope.py` is the **phase gate**. It is not:

- a standards checker — it *invokes* those (`standards-enforcement-automation`)
- an infrastructure checker — that is `check_infra.py`
- a branch state reporter — that is `branch_state.py`
- CI — CI is repository-wide; this is phase-scoped
