# Code standardization baseline evidence

[Proposal](proposal.md) · Comparison commit `6b44ed348617471dc9db51b251bd7952c05a92f0` · Measured 2026-12-17

These are the original measurements, including the intermittent ledger failure. The proposal records the later confirmation and acceptance thresholds. Execution results are in progress.md.

### What must keep working

Callers can use the combined client or import game-specific clients, models and enums. Query helpers also have their own import path (README.md:72-95, README.md:135-144). The root deliberately binds selected storage names and keeps query helpers grouped (src/scrydex/__init__.py:44-69). The shared layer supplies namespace behavior, storage and transport. The combined client imports all six games (src/scrydex/clients/unified.py:5-11). The package tests check export bindings, exception exposure, type availability and lazy vision loading (tests/unit/test_surface.py:95-184). None of those tests alone compares all signatures before and after.

### Measured baseline

All counts below are from 2026-12-17 on Windows, Python 3.14.3, at the comparison commit. Local checks used the project virtual environment, disabled bytecode and persistent tool caches where applicable, and used temporary test data. No live requests. The initial pytest run hit a Windows permission error creating the shared temporary directory. The fresh isolated run below replaces that attempt.

The offline CI unit command with four decimal places for coverage gave **2,009 passed, 2 skipped, 1 failed, 97.4928% branch-inclusive coverage**. Grouping `pytest tests/unit --collect-only -q` node IDs by directory gave 2,012 cases. Counts were account 19, api 50, clients 43, config 82, core 377, events 43, lib 221, models 528, one_piece 15, pokemon 96, query 209, root 117, storage 207 and utils 5. All passed except the following.

- Core skipped Pokémon and One Piece because they serve sealed products (tests/unit/core/test_tcg_clients.py:290).
- Root failed at tests/unit/test_ledger.py:200-218. The nested session correctly refused three credits against a cap of two. Its stdout ended with seven warnings about unclosed SQLite connections instead of the expected “no tests ran”. That test passed alone. The origin of the connections is unresolved.

The configured Ruff 0.17.5 command `ruff check src tests examples` failed with seven W505 findings. The five in scope match the width column below, at src/scrydex/config/__init__.py:10, tests/integration/conftest.py:159, tests/unit/core/test_cards.py:239, tests/unit/pokemon/test_resources.py:258 and tests/unit/utils/test_logging.py:19. The others are examples/01_sdk_configuration.py:56 and examples/14_webhook_events.py:75. Configured mypy 2.4.1 passed on 231 source files. It targets Python 3.12 and does not check tests by default (pyproject.toml:160-163).

### Area and rule counts

I enumerated `*.py` recursively in both trees, grouped script records by path and rule, and independently parsed the files with Python's AST. Bare areas are under `src/scrydex`, `t/` means `tests/`, and `u/` means `tests/unit/`. Root rows count direct files only. A dot means zero. Each group reads left to right. Counts are reports, so the same line can contribute more than once.

| Area | Files | Layout errors | Warnings | Doc errors | Doc review | AST sample |
|---|---:|---|---|---|---|---|
| account | 4 | · · 2 · · · · | 1 · | · · · · | · · · | · · |
| api | 4 | 3 · 1 · 1 · · | 1 3 | · · · 1 | · · · | 2 · |
| clients | 3 | · · 2 · · · · | · · | · · · · | · · · | 1 · |
| config | 9 | 3 · 12 · 1 20 2 | 1 · | 1 · · · | · · · | · · |
| core | 7 | 16 · 49 3 53 43 · | 5 9 | · · · · | · 2 · | 14 · |
| events | 4 | 3 · 11 · 5 2 2 | 1 2 | · · · · | · · · | 6 · |
| gundam | 20 | 18 121 · 18 · · · | · · | · · · · | · · · | 6 · |
| lib | 17 | 57 41 1 17 3 · · | 1 · | · · · · | · · 1 | · · |
| lorcana | 21 | 62 · · 18 · · · | · · | · · · · | · · · | 4 · |
| models | 11 | 3 · 2 · · · 1 | · · | · · · · | · · · | 3 · |
| mtg | 19 | 17 99 1 13 · · · | · · | · · · · | · · · | 4 · |
| one_piece | 23 | 30 455 1 17 · · · | 1 · | · · · · | · · · | 5 · |
| pokemon | 34 | 618 · 9 51 13 3 1 | 1 1 | · · · · | · · · | 11 · |
| query | 6 | 6 · 7 · 1 · 3 | 1 · | · · · · | 1 · · | 10 · |
| riftbound | 17 | 9 137 · 11 · · · | · · | · · · · | · · · | · · |
| root | 5 | 5 · 5 · 7 · 9 | · 1 | · · · · | · · · | 2 · |
| storage | 23 | 18 · 59 · 30 6 2 | · 3 | · · · · | 13 · · | 15 · |
| utils | 4 | 2 · 1 · 1 · · | 2 · | · · · · | · · · | 2 · |
| t/integration | 4 | 3 · 9 · 2 · · | 6 1 | 1 9 · · | · 4 · | 3 4 |
| t/root | 1 | · · · · · · · | · · | · · · · | · · · | · · |
| t/support | 4 | 12 · 1 · 12 4 · | 5 · | · · 2 · | · 1 · | 10 · |
| u/account | 2 | 1 · 6 · · · · | 1 · | · · · · | 1 · · | 2 14 |
| u/api | 3 | 3 · 4 · 4 · · | 14 · | · · · · | 1 · 1 | 2 29 |
| u/clients | 2 | 2 · 10 · · · 4 | · · | · · · · | · 1 · | 1 23 |
| u/config | 2 | 2 · 19 · · 6 · | 1 1 | · · · · | · · · | 2 65 |
| u/core | 8 | 9 · 38 · · · 6 | 14 10 | 1 · · · | 5 2 · | 14 73 |
| u/events | 3 | 35 · 4 · · · · | 4 · | · · · · | · 2 · | 5 20 |
| u/lib | 4 | 11 · 10 · · · · | 2 1 | · · · · | · 3 · | 5 51 |
| u/models | 4 | 18 · 8 · · · · | 1 4 | · · · · | 2 · · | 14 67 |
| u/one_piece | 1 | 5 · 6 · · · 1 | 1 · | · · · · | · · · | 1 13 |
| u/pokemon | 7 | 48 · 41 · 4 · 25 | 28 3 | 1 · · · | 2 · · | 16 82 |
| u/query | 8 | 6 · 26 · · · · | 4 2 | · · 4 · | 3 2 4 | 21 101 |
| u/root | 6 | 14 · 11 · 2 · 4 | 20 1 | · 1 · · | · 3 · | 1 23 |
| u/storage | 8 | 19 · 120 · 1 6 4 | 8 2 | · · 1 · | 5 6 · | 20 97 |
| u/utils | 1 | · · · · · · · | 1 · | 1 · · · | 1 · · | · 2 |
| Total | 299 | 1058 853 476 148 140 90 64 | 125 44 | 5 10 7 1 | 34 26 6 | 202 664 |

- **Layout errors** follow `assign-align`, `tab`, `trailing-comma`, `trailing-space`, `param-align`, `kwarg-align`, `quote`. **Warnings** follow `wide-line`, `chain-arg`. Running `check_style.py src/scrydex tests --strict --format json` returned 1 with 2,829 errors and 169 warnings. Other rules returned zero. See the tabs and whitespace in src/scrydex/gundam/enums/effect_keyword.py:11-20 and the nested argument at src/scrydex/api/http.py:94.
- **Doc errors** follow width, bold, dash, missing path. **Doc review** follows history, emphasis, how a fact was found. Running `python -I lint_docs.py src/scrydex tests` with the script path resolved from the repository root returned 1 with 23 errors and 66 review items. The reference at src/scrydex/api/utils.py:3 omits the path prefix the checker expects. The actual file is src/scrydex/api/http.py:1.
- **AST sample** counts single-line `ImportFrom` statements with multiple names and sync or async `test_*` definitions without a docstring. These are review candidates outside the two linters' coverage, never extra script failures. Compare tests/support/cases.py:21-26 and tests/unit/utils/test_logging.py:43-51 with .agents/skills/import-organizing/SKILL.md:215-227 and .agents/skills/docstring-writing/SKILL.md:145-158. A test function can generate many pytest cases.

### Package checks and script limits

- `check_naming.py src/scrydex --strict --format json` returned 0. Every VIS001–015 and CAS001–006 count was zero across all SDK areas after suppression. Searching Python files for named ignore comments found 16 VIS013, one VIS010 and one VIS002. The last preserves the architectural name `core` (src/scrydex/core/__init__.py:1, docs/architecture.md:9-16). The checker filters findings before emission (.agents/skills/naming-conventions/scripts/check_naming.py:109-120). `surface.py src/scrydex` listed 100 root names and a lookup with `--lookup setup_logging --tests tests` confirmed its definition at src/scrydex/utils/logging.py:23.
- `check_imports.py src --root scrydex --isolated pokemon lorcana mtg gundam one_piece riftbound --json` returned 1. The six game packages follow docs/architecture.md:9-16, with shared enums in docs/architecture.md:128. Storage had seven IMP001 and seven IMP003 on the same seven statements. Root had five IMP006 in src/scrydex/vision.py:4-13. All other SDK areas and IMP002/004/005 were clear. The checker resolves a parent import and examines the resulting absolute path as well (.agents/skills/import-organizing/scripts/check_imports.py:98-119).
- Both package checks require a package initializer. The external `tests` tree lacks one, so these counts are **inapplicable** there. Naming's `--include-tests` only expands the package being traversed (.agents/skills/naming-conventions/scripts/pkgindex.py:167-182, .agents/skills/import-organizing/scripts/check_imports.py:134-141). Use manual test review alongside layout and doc checks. Preserve absolute cross-suite imports and direct backend access under .agents/skills/import-organizing/references/packages.md:65-76 and .agents/skills/naming-conventions/SKILL.md:130-134.
- Layout and doc self-tests passed 79 and 39 cases. Naming passed with 16 findings in seven sample modules. Its 14 expected codes include a zero expectation for VIS015 and omit VIS001, VIS002, VIS007–010 and VIS012 (.agents/skills/naming-conventions/scripts/test_checks.py:135-150). The import skill has no corresponding test script. The doc tools passed same-tree AST smoke checks on 231 and 68 files. I exercised `ranges.py` and `rep.py --dry-run` on src/scrydex/api/utils.py:1-5. These runs establish tool operation only.

### Rule collisions and blind spots

| Evidence | Decision for this refactor |
|---|---|
| Naming and docs define public through root exports (.agents/skills/naming-conventions/SKILL.md:28-50, .agents/skills/docstring-writing/SKILL.md:137-144). The README also promises game imports, including names shared by different games (src/scrydex/__init__.py:7-11). | Preserve both surfaces. Never flatten game names, promote helpers, or rename `core` to silence a checker. Review the reasons for every suppression. |
| The import sweep calls for Ruff import fixes, while the same skill requires dependency then descending-length order (.agents/skills/import-organizing/SKILL.md:169-212). A read-only `ruff check --select I,TID252 --statistics src/scrydex tests` produced 334 I001 and 13 TID252. The latter map to the seven step imports. | CI enforces E, F and W505. Use the optional scan diagnostically. Preserve hand ordering per .agents/skills/import-organizing/references/tooling.md:3-27. Avoid sorting and formatting. Ruff ignores E221/E251/E272 so alignment is compatible. Respect 88 for code and 79 for prose. Leave advisory 80-column overruns alone (pyproject.toml:106-145, .agents/skills/python-layout/SKILL.md:68-107). |
| The general import rule bans upward imports even in type guards. The test reference illustrates an upward helper import, and the architectural test strips type guards (tests/unit/test_surface.py:250-264). | Keep both inspections. Use the stricter SDK check for static imports and the existing runtime check for layering. Use the suite-specific rule for tests. Keep framework-resolved types at runtime (.agents/skills/import-organizing/SKILL.md:229-237). |
| Naming reserves `Final` for fixed values. Overriding a final value with a class variable produced two errors in an isolated mypy Python 3.12 probe. Actual event dispatch uses overridable `ClassVar` declarations (src/scrydex/events/models.py:48-50, src/scrydex/events/models.py:158). | No current mypy conflict found. Preserve overrides, Pydantic field membership and enum values. Check inherited names and string lookups before any internal rename. |
| The layout text requires a comma on multiline calls. Its checker skips a closer on the last item's line (.agents/skills/python-layout/SKILL.md:191-209, .agents/skills/python-layout/scripts/check_style.py:229-259). The outer call at src/scrydex/events/models.py:161-168 ends in `})`. | Record the missed outer comma separately from the inner set. Also check multi-name imports and doc coverage manually. The geometry checker and prose linter do not claim those checks. |
| The missing-file pattern only inspects double-backtick paths (.agents/skills/docstring-writing/scripts/lint_docs.py:64-66). The bare references at tests/unit/core/test_cards.py:239 and tests/unit/pokemon/test_resources.py:258 point to a missing file, verified with `Test-Path`. | Keep the limit assertions and describe the constraint accurately. Record the path detection gap with both bare and delimited examples. |

### Dependencies that constrain parallel work

I walked `Import` and `ImportFrom` nodes including guarded and local imports, then checked fixture parameters and the actual shared definitions. Each game uses core, lib, models and query, with no direct sibling game import found. Compare src/scrydex/gundam/namespace.py:5-14, src/scrydex/mtg/models/card.py:13-19 and src/scrydex/riftbound/namespace.py:8-19. Pokémon additionally imports storage and utils (src/scrydex/pokemon/repository.py:6-9).

The tests cross these boundaries. Pokémon language tests use MTG and Lorcana (tests/unit/pokemon/test_languages.py:174-195). One Piece products and Pokémon resources both use the copied database (tests/unit/one_piece/test_products.py:18-49, tests/unit/pokemon/test_resources.py:133-134). The session template and autouse network block live in tests/unit/conftest.py:34-80. The six-game table imports the fakes, payloads and prices (tests/support/cases.py:17-34), and core tests consume that table (tests/unit/core/test_cards.py:29-40). The ledger harness reads both root and integration hooks and imports the refresh writer (tests/unit/test_ledger.py:32-36, tests/unit/test_ledger.py:300-348). These resources need coordinated reviews.
