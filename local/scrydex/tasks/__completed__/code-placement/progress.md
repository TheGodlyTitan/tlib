# Code-placement upgrade — progress

Preamble (every thread reads it first):
`.local/branches/code-placement/upgrade-prompt.md`
Per-phase prompts: `.local/branches/code-placement/prompts/phase-<N>.md`
Proposal: `.local/branches/code-placement/upgrade-proposal.md`

One thread per one or two phases, run one at a time, no subagents. Each
thread amends the *next* thread's prompt with what the baseline prompt did
not know — see the preamble's **Handoff protocol**.

Branch: `code-placement`, off `domain-namespace` at `db30089`.
Interpreter: `.venv/Scripts/python.exe` (the package is not on the bare
`python`'s path; `python -c "import scrydex"` fails outside the venv).

## Phases

| # | What | State | Commit | Gate |
|---|---|---|---|---|
| 0 | Stale docstrings + architecture.md | landed | `768f8d9` | `import scrydex` OK, `tests/unit` 1986 passed / 2 skipped |
| 1 | Delete `vision/client.py` + 4 dead aliases | landed | `4368c53` | `import scrydex.vision` OK, surface 34 passed, `import scrydex` OK, unit 1986 passed / 2 skipped (206.84s). Graph exception below. |
| 2 | Fold `PAGE_SIZE` into `core/resource.py` | landed | `8843595` | `from scrydex.core import PAGE_SIZE` OK, core and Pokémon 471 passed / 2 skipped, one definition, `import scrydex` OK, unit 1986 passed / 2 skipped (217.36s) |
| 3 | `USAGE_PATH` → `api/utils.py` | landed | `2a52785` | API export OK, API and account 69 passed, no API importers of account, `import scrydex` OK, unit 1986 passed / 2 skipped (204.75s) |
| 4 | `lib/models/` → `models/` | landed | `05477d5` | Precheck 36 / 0, two Riftbound splits, both searches empty, `import scrydex` OK, hierarchy and surface 459 passed, unit 1986 passed / 2 skipped (201.91s) |
| 5 | Flatten `lib/common/` → `lib/` | landed | `53396c4` | Library and models 749 passed before and after, stale paths 0, six game facade cycles, `import scrydex` OK, unit 1986 passed / 2 skipped (200.15s) |
| 6 | Collapse `vision/` → `vision.py` | landed | `7c87655` | `import scrydex.vision` OK, surface 42 passed, graph exits 1 with vision and 0 without, `import scrydex` OK, unit 1994 passed / 2 skipped (216.03s) |
| 7 | `LegalityStatus` + `ProductCondition` → `lib/` | landed | `830a6f6` | Focused tests before and after 1059 passed / 2 skipped, game exports and identity OK, duplication exit 0 with 0 identical pairs, `import scrydex` OK, unit 1994 passed / 2 skipped (212.36s) |
| 8 | `includes.py` + `fresh_filter` → `storage/` | landed | `git log -1 --grep="^code-placement phase 8"` | Storage and utils 212 passed, helper references confined to storage and the Pokémon comment, `import scrydex` OK, unit 1994 passed / 2 skipped (195.26s) |
| 9 | Share zero TTL validation | landed | `6182192` | Config 82 passed, one validator definition, `import scrydex` OK, unit 1986 passed / 2 skipped (192.08s) |
| 10 | `ListingEntity` → `pokemon/` | skipped | — | Q1 answered DEFAULT: leave in `models/entity.py` |

## In progress

Thread 5 is complete. Phase 7 required no changes to the phase 8 prompt.
Phase 8 closed the scheduled work. No further phase is scheduled.

## Publication review follow-up (2026-12-16)

The original zero-orphan target was unmet at phase 8. Under Q2 the
acceptance criteria now require exactly `{scrydex.vision}` until a real
source consumer exists. Restore zero then. F1 remains open independently.
The only permitted game imports from shared code are one each from
`scrydex.vision` to `lorcana`, `mtg`, `pokemon` and `riftbound`.

Q3 made both image helpers private. The surface suite checks resolved
runtime dependencies, enum identity and vision exports in either import
order. The architecture guide records the placement rules.

Verification found 2,010 unit tests passing, 2 skipped and 97.49% coverage.
The focused suites passed all 78 tests and both vision orders passed 8 each.
The graph matched the table below and exited 1 for F1. Duplication exited
0 with no identical enum pairs.

The publication follow-up removed five unused imports and aligned CI and
the PR checklist on `ruff check src tests examples`. The repository has
no top-level `scripts/` directory. The migration reader asserts that
`PRAGMA user_version` returned a row before reading its value. Ruff,
mypy over 231 source files and `git diff --check db30089` passed locally.

(A phase row's commit sha is written in the *next* phase's commit: amending
the phase's own commit to carry its sha changes that sha. The state and
the gate result do land in the phase's own commit, which is what a
successor needs.)

## Baseline and measured signals

Baseline measured on `db30089` on 2026-12-15. Final checks ran on
2026-12-16 with all six games as features and vision included in the
shared modules.

| Signal | Before | After |
|---|---|---|
| `duplication.py` exit code | 1 | 0 |
| `duplication.py` `identical_enum_pairs` | 2 | 0 |
| `import_graph.py` `orphans` | 1 (`scrydex.vision.client`) | Exactly `{scrydex.vision}` under Q2 |
| `import_graph.py` `shared_imports_feature` | 8 (4 `vision/types.py`, 4 `vision/models/matches.py`) | 4 (all from `vision.py`) |
| `import_graph.py` `feature_imports_feature` | 0 | 0 |
| `import_graph.py` runtime cross-package cycles | 0 | 0 |
| `import_graph.py` `facade_cycles` | 8 | 6 (game facades) |
| `grep -rn "scrydex.lib.models" src tests` | 2 test files (+ `.pyc`) | 0 |
| `grep -rn "^from scrydex.models import" src/scrydex/models` | 0 | 0 |
| `grep -rn "PAGE_SIZE = " src` | 2 | 1 (`core/resource.py:48`) |
| Cross-package deep imports in `src/` | 0 | 0 |
| `pytest tests/unit` | 1986 passed, 2 skipped (219s) | 1994 passed / 2 skipped (195.26s) |
| `import scrydex` | OK | OK |

The graph exits 1 because `scrydex.vision` imports Lorcana, MTG, Pokémon
and Riftbound. The orphan count is separate. Only the surface test imports
vision, and the graph scans `src/`. All other acceptance targets passed.

## Deviations and open questions

- Phase 8 moved `test_datetime.py` in full to `storage/test_fresh_filter.py`.
  All six tests exercise the SQL fragment. They use `utcnow` to prepare
  timestamps and there were no separate clock tests to leave behind.
  The moved helper and test bodies matched their original syntax trees.
  Three repositories still import `validate_model` from utils. The
  repository facade's `__all__` is unchanged.
- Phase 7 used `git mv` on the Pokémon copy of `ProductCondition`.
  Git displays the short rewritten file as an addition and two deletions
  at its default rename threshold.

- Phase 7 found no `tests/unit/lorcana/` directory. The literal command
  collected no tests. The replacement ran the three existing directories
  and every other unit file mentioning Lorcana. The same set passed
  before and after the move. Pytest needed access to its Windows temp
  directory. The import checker still reports only the existing migration
  and vision findings.

- Phase 6 preserved all seven model classes and `VisionSupertype`. The
  generated `VisionResponse` JSON schema matched the original. Git shows
  the move from `models/matches.py` with `-M20%`. The surface test now
  checks ten shared locations, including files and bare game imports.
  F2 is closed. F1 remains open with four edges from `scrydex.vision`.
  The phase requires the absolute model and game imports, so the import
  checker reports five IMP006 findings there. Its other findings are
  confined to the seven existing storage migrations.
- Phase 5 renamed `test_common.py` to `test_shared_enums.py` to distinguish
  the shared vocabulary from the base class tests in `test_enums.py`.
  The ten modules depend only on `.enums`. Their star imports follow
  descending length. The language bindings remain outside `__all__`.
  Graph exit 1 reflects four vision imports. Vision remains the only orphan.
  The baseline hit WinError 5 until pytest had access to its temp directory.
- Phase 4 followed the four named files (proposal moves 1-4). The surface
  test called `issubclass` on `is_tcg_base` after the facade gained the
  hierarchy. It now requires all nine hierarchy exports and checks every
  other export for game scoping. The `lib` summary drops the model bases.
  The graph still shows seven facade cycles, zero runtime cycles and the
  four known vision edges. The import checker flags only existing parent
  imports in seven storage migrations and `vision/models/matches.py`.
  The first unit run could not access pytest's temp directory (WinError 5).
  The standalone rerun with `-x --tb=short` completed the full suite.
- Phase 9 uses a before validator on `ConfigModel` scoped to `ttl`,
  `endpoint_ttl` and `entity_ttl`. In an isolated Pydantic test, returning
  `None` inside the `TTL` branch failed duration validation for both `0` and
  `timedelta(0)`. Existing tests cover both inputs on all three fields.
  Zero retries and byte limits stayed zero. The path checks remain separate
  because sharing them would require passing field names and error messages.
- Phase 3 also updated seven imports with owner approval. Removing the
  account binding would have broken `core/client.py`, five unit test files
  and `tests/integration/conftest.py`. The integration fixture was syntax
  checked only. The graph still exits 1 with the four known vision imports
  and lists `scrydex.vision` as an orphan. No runtime cycles appeared.
- Phase 1 started with a clean tree. `c187369` deleted the empty client and
  `2699786` updated the imports. The phase commit records verification only.
  The explicit `from ..types import VisionSupertype` instruction overrides
  the import skill's IMP001 and IMP003 rules until phase 6 collapses the package.
- Phase 1 missed the original zero-orphan target. Removing the only internal import
  of the vision facade leaves `scrydex.vision` itself with no importers.
  The graph counts packages and excludes tests. The surface test still
  imports vision. Graph exit 1 comes from the four expected game imports.
  Keep the measured count visible in the final acceptance report.
- The publication follow-up removed the trailing whitespace introduced in
  `2699786` in `storage/manager.py` and `storage/migrations/migration.py`.
  The typing aliases are unchanged.

- **Phase 0 fixed two claims the proposal did not list, both in files it
  was already editing.** `docs/architecture.md:114` named `api/usage.py`
  where `api/` holds `utils.py` (same stale tree block as F15's four), and
  `docs/architecture.md:26` repeated `images.py`'s false "nothing imports
  it but `core/client.py`" (F14's second docstring, same sentence, other
  document).
- **Two multi-line `from scrydex.lib import (...)` blocks mix a base with
  enums**, so phase 4 is 36 single-line rewrites *plus* 2 statement
  splits, not 36 alone. The proposal's "0 of the 36 also name an enum"
  check only matched single-line imports: `riftbound/models/card.py:12`
  names `CardEntity` beside four enums and
  `riftbound/models/expansion.py:7` names `ExpansionEntity` beside three.
- **F14's fifth docstring is not fixed in phase 0.** `core/collection.py:4`
  names `BaseResource.sweep` where the walk is `_sweep`; phase 2 deletes
  that file outright, so editing its docstring then removing it is a
  no-op diff. The corrected sentence is carried into `core/resource.py`
  with `PAGE_SIZE` in phase 2 instead.

## Out-of-scope findings

- The SQL package-data gap, enum overrides and single `sweep` caller remain open.
