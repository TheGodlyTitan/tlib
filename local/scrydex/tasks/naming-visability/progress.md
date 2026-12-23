# Naming and visibility progress

**Resume with [phase 2](prompts/phase-2.md).** Read the [roadmap](roadmap.md)
and [reviewed conventions](reviewed.md) first. Phase 1 is complete.
Use the frozen [baseline](baseline.md) and [inventory](inventory.md).

## Phase status

| Phase | State | Evidence or last checkpoint | Next prompt updated |
| --- | --- | --- | --- |
| [1. Inventory the tree and capture the baseline](prompts/phase-1.md) | done | 318 paths, 252 exports, offline checks complete | [Phase 2](prompts/phase-2.md) |
| [2. Protect the public contract before renaming](prompts/phase-2.md) | ready | Compare PACKAGES with nine namespaces | — |
| [3. Review shared types, configuration and errors](prompts/phase-3.md) | pending | — | — |
| [4. Review transport, storage and utilities](prompts/phase-4.md) | pending | — | — |
| [5. Review query and event namespaces](prompts/phase-5.md) | pending | — | — |
| [6. Review base classes, clients and root modules](prompts/phase-6.md) | pending | — | — |
| [7. Review Pokémon as the first game](prompts/phase-7.md) | pending | — | — |
| [8. Review every remaining game](prompts/phase-8.md) | pending | — | — |
| [9. Sweep tests and support code](prompts/phase-9.md) | pending | — | — |
| [10. Verify coverage and close the sweep](prompts/phase-10.md) | pending | — | Final summary |

Use ready, active, blocked, done or pending. Keep the resume link and the
table consistent. Replace the opening planning note when phase 1 starts.
Append dated checkpoints below. Keep earlier evidence when resuming.

## Planning observations

At planning time the checkout reported branch `code-placement`, HEAD
`b63b8ec`, a modified `.gitignore` and a deleted
`.local/branches/code-placement/progress.md`. Leave unrelated changes
alone. Recheck the current state in every thread.

The initial file search found 231 SDK and 68 test Python files. These counts
are orientation only. Phase 1 owns the verified manifest and test baseline.
Keep `inventory.md`, `baseline.md` and collection records in this directory.

## Checkpoint format

Copy this block for each work session. Record partial work before stopping.

### Phase N / YYYY-MM-DD / state

- Branch, HEAD, relevant dirty paths and changes since last checkpoint
- Reviewed scope, inventory counts, findings and files changed
- Decisions, compatibility exceptions and evidence
- Exact commands, outcomes, pass/fail/skip counts and baseline differences
- Open issues, owner, remaining paths and first action to resume
- Successor prompt edited, sections repaired and verified assumptions
- Next thread link or final coverage summary

## Work log

### Phase 1 / 2026-12-16 / active

- Checkout batch. Read roadmap, reviewed, playground, tests/README and phase 2.
  `git status --short`, `git branch --show-current`, `git rev-parse --short HEAD`,
  `git diff --stat`, `git diff --cached --stat` and `git diff | Select-Object -First 45`
  confirm code-placement b63b8ec, only modified .gitignore and deleted
  .local/branches/code-placement/progress.md, nothing staged. No SDK/test edits.
- Offline batch. Saved unit.txt and integration.txt (2012 and 3 collected),
  surface 58 passed, playground and both diff checks clean. Unit sandbox
  failed at temporary directory setup, rerun with access underway.
  Remaining work covers both trees, runtime snapshot, release diff and handoff.
- Manifest batch. scans.md and inventory.md cover 231 SDK and 68 test
  modules plus 19 references. All 318 tracked, no extra or missing paths.
  Two SDK lists absent. Next verify public imports, identities, contracts,
  historical differences and cross-file consumers before handoff.
- Runtime batch. Captured nine independent imports and compared every
  list with 5d0bc5a and db30089. Identity checks passed. No list delta
  from db30089. Older Domain and repository paths need a ruling.
  Remaining work is keyword supplement, reference rulings and handoff.
- Reference and handoff batch. Supplemented baseline with search dictionaries
  and examples. Inventory contains owner, rules, consumer, risk and proposed
  disposition by group. Repaired prompts 2, 4 and 8. Next check exact
  manifest and prompt sets, saved IDs and working state before closure.

### Offline reproduction

Historical commands from the repo root. **Preserve the frozen files.**
For later comparisons omit Set-Content/Add-Content pipes or redirect
to separate files. [scans.md](scans.md) holds the four executable blocks.
The first three emitted the evidence before editorial notes were added.
The last checks the completed documents.

~~~powershell
.venv/Scripts/python.exe -V
.venv/Scripts/python.exe -c "import scrydex; print(scrydex.__file__)"
.venv/Scripts/python.exe -m pytest tests/unit/test_surface.py -q
$p='.local/branches/naming-visability'
.venv/Scripts/python.exe -m pytest tests/unit --collect-only -q | Set-Content -Encoding utf8 "$p/unit.txt"
.venv/Scripts/python.exe -m pytest tests/integration --collect-only -q | Set-Content -Encoding utf8 "$p/integration.txt"
.venv/Scripts/python.exe -m pytest tests/unit -q
.venv/Scripts/python.exe -m pytest tests/unit -q -x --tb=short | Select-Object -Last 24
.venv/Scripts/python.exe -m pytest tests/unit -q
.venv/Scripts/python.exe .local/branches/naming-visability/playground.py
git diff --check -- src/scrydex tests
git diff --cached --check -- src/scrydex tests
git tag --sort=-version:refname
git log -1 --oneline main
git rev-parse origin/main
git log -1 --format=%h domain-namespace
git show main:src/scrydex/__about__.py
Get-Content build/lib/scrydex/__about__.py
git ls-files --others --exclude-standard src/scrydex tests
rg '(__all__\.|__all__\s*\+=|\b__\w+\b(?<!__))' --pcre2 src/scrydex tests -g '*.py'
rg 'getattr\(|setattr\(|\.(_request|_url|_read_plan)\(' src/scrydex tests -g '*.py' | Measure-Object
rg 'from scrydex|client\.usage\(' README.md docs examples -g '*.py' -g '*.md' | Measure-Object
rg '(_restore_scoped|_ORDER_BY|_snapshot\(|_write_atomic|_prune_folder|_none_to_empty)' src/scrydex | Measure-Object
rg -n '\b(_price|_REFUSED)\b' tests/unit/events/test_dispatch.py tests/unit/query/test_lucene.py
$scan=".local/branches/naming-visability/scans.md"
.venv/Scripts/python.exe -c "from pathlib import Path; exec(Path('$scan').read_text(encoding='utf8').split('~~~')[1])" | Set-Content -Encoding utf8 "$p/inventory.md"
.venv/Scripts/python.exe -c "from pathlib import Path; exec(Path('$scan').read_text(encoding='utf8').split('~~~')[3])" | Set-Content -Encoding utf8 "$p/baseline.md"
.venv/Scripts/python.exe -c "from pathlib import Path; exec(Path('$scan').read_text(encoding='utf8').split('~~~')[5])" | Add-Content -Encoding utf8 "$p/baseline.md"
.venv/Scripts/python.exe -c "from pathlib import Path; exec(Path('$scan').read_text(encoding='utf8').split('~~~')[7])"
git status --short
~~~

- Python 3.14.3, local src/scrydex/__init__.py. Surface 58 passed.
  Unit collection 2,012, integration collection 3, no live tests or refresh.
  Playground four passed, both scoped diff checks clean. No Python files
  changed, so no changed-file Ruff run.
- Environment failure separated from SDK results. Sandbox full run 1,022
  passed and 990 errors. Diagnostic stopped after 12 passes and one
  WinError 5 in tests/unit/conftest.py:63 creating pytest-of-albie.
  Same full command with Temp access returned 2,010 passed, 2 skipped
  in 200.02s. Both skips at test_tcg_clients.py:290 for Pokémon and
  One Piece sealed products. No unresolved test failures.
- No tags, main and origin/main 5d0bc5a, domain-namespace db30089.
  Main and build declare 1.0.0. Release provenance unresolved.
  No untracked files in scope, no mangled or augmented list hits.
  Reference filters found 93 lookup/call lines, 62 documentation/example
  lines and 18 selected persistence/helper lines. Confirmed _REFUSED
  white-box import and EVENT_PRICE test alias. See inventory decisions.
- The initial runtime recipe hit a fence delimiter inside a string.
  Escaped it before recording the successful snapshot. Reconciliation
  verified 318 unique disk/index paths, 2,015 unique collected IDs,
  252 listed names in nine fresh-checked namespaces and matching prompt
  expectations. Working changes still match the incoming two paths.

### Phase 1 / 2026-12-16 / final checkpoint

- [Inventory](inventory.md), [baseline](baseline.md), [recipes](scans.md),
  [unit](unit.txt) and [integration](integration.txt) are complete.
  All 299 Python paths have an owner and initial review state. All
  19 non-Python paths accounted for. No phase 1 paths remaining.
- Replaced phase 2 incoming notes and added all nine literal lists,
  release and documentation gaps, missing events coverage, shared
  identities, TypedDict and annotation risks, verified test paths and
  fresh import check. Corrected phase 4 manual migration registration
  and phase 8 shared repositories. No additional games found.
- Only these planning files, prompts 2/4/8 and this log changed.
  Ignored, uncommitted, no branch switch. Preserve this workspace.
  [Phase 2](prompts/phase-2.md) starts with the surface command and
  PACKAGES comparison. Phases 3–10 remain pending.
