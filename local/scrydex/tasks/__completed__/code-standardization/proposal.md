# Code Standardization Proposals

## Overview

Standardize the SDK and its tests while checking where the four Python standards and their scripts disagree. Review every area before seeing its diagnostics. Keep shared fixtures stable so independent games can run in parallel. Logging through phase 5a is complete. Resume the interrupted enum review after approval.

### Alignment
**Goal:** Bring `src/scrydex` and `tests` into line with the existing Python skills while preserving behavior and testing how well the scripts enforce each rule.
**Done when:** Every area has a manual review and a script comparison, with every exception explained. Exports, signatures, test cases, assertions and coverage are preserved. Offline checks meet the gates in §4. Every checker discrepancy has a reproducer, and every readability cost and proposed new rule is recorded for the owner.
**Assumptions:** The merged main commit `6b44ed3` is the comparison point. The documented game and query imports are part of the caller contract.

## §1 - Current State Summary

### Findings that determine scope

On Windows with Python 3.14.3 at `6b44ed3` on 2026-12-17, the 299 Python files across 35 areas produced 2,829 layout errors and 169 warnings. The docs checker found 23 errors and 66 review items. Naming passed after existing suppressions. Imports produced seven pairs of storage reports and five vision reports. The scripts miss some nested calls, import forms and test documentation. Manual inspection must cover quiet files too.

The initial offline run passed 2,009 cases with two expected sealed-product skips and one intermittent ledger failure. SQLite warnings changed the nested session's output. The isolated test passed. Configured mypy passed. Ruff reported five in-scope W505 findings and two in excluded examples. Hosted CI was unverified.

Preserve root, game and query APIs, enum order, model fields and overrides. Keep runtime types available. Follow dependency ordering and the written alignment rules. Enforce 88 columns for code and 79 for prose. Treat optional import sorting as diagnostic. Retain justified migration exceptions when a facade import would create a cycle. Keep paid requests and changes to the four standards outside this branch.

[Supporting evidence](evidence.md) contains the area and rule counts, commands, citations, dependency analysis and rule conflicts.

Evidence SHA-256: `eab11615f964bf92fb6a17d12499044bfa8a84c337627b48ae7aae2c91ff3733`

### Acceptance gates derived from the baseline

The archived phase 1 run at 6b44ed3 confirmed the 35 area rows. It gave 2,010 passes, two sealed-product skips, seven SQLite warnings, 97.49280230326296% coverage and ten isolated ledger passes. Keep the original intermittent failure above. Use the six inventory hashes in progress.md and the logging delta recorded under phase 2. Compare all 2,012 parameterized cases, marks and skips, 1,471 assertions, 231 modules, 250 class contracts, 78 enums and 78 model field sets. Preserve public names, order, bindings, signatures, defaults and member kinds.

Clear confirmed layout and prose errors and in-scope W505. Explain all warnings, manual candidates, suppressions and exceptions by area and rule. Keep naming clean, remove five vision reports and justify any remaining paired migration findings. Reconcile all 299 files with manual review and diagnostics. Reuse good/bad probes and require a control and reproducer for every discrepancy. Preserve evidence of readability costs and suggested rules. No new failures, weaker assertions or coverage loss. Require configured mypy, the 97% floor and actual Ubuntu 3.12 and 3.14 CI results. Track the two example W505s and identical ledger failures separately as CI blockers. Exact final commands are in §4.

## §2 - Principle Evaluations

These criteria measure whether a mechanical refactor can preserve observable behavior and give reviewers trustworthy evidence. Proposed verdicts assess the design. Actual acceptance requires the checks in §4.

| Criterion | Current | Proposed |
|---|---|---|
| Apply mandatory layout and prose rules throughout both trees | violates — the baseline has errors in production and tests | meets — every area must clear confirmed violations or document a specific incompatibility |
| Keep import direction and initialization safe | partially meets — game isolation holds, but migration steps climb and vision uses absolute sibling imports | partially meets — vision can use sibling imports, but migration depth remains a documented exception if the safe path requires a redesign |
| Preserve supported imports and shared-layer boundaries | meets — surface tests passed, including game-specific bindings and vision isolation | meets — keep those guarantees and compare the full contract before accepting a change |
| Preserve effective tests and offline behavior | partially meets — the network block works, but the ledger assertion failed in the combined run | partially meets — case and assertion comparisons guard against regressions, while the existing failure needs independent verification |
| Detect violations beyond script coverage | partially meets — self-tests pass but skip cases identified in §1 | meets — independent review, positive and negative examples and discrepancy records cover each applicable rule |
| Make readability losses and missing conventions visible | unscorable — the source cannot establish which changes cost readers clarity | meets — each area returns explicit findings or a reviewed empty result |
| Meet the configured CI checks | violates — local Ruff and the full unit run failed, though typing and the coverage floor passed | partially meets — scope clears in-tree lint and preserves coverage. External lint and the ledger outcome still determine overall CI status |

## §3 - Proposed Upgrade

### Preserve contracts while changing presentation

Keep the existing packages and ownership. Apply layout to equivalent expressions, align related declarations, preserve enum order and values, and review each nested argument before binding it locally. Keep evaluation order, short-circuiting and exception timing. For example, a cache hit must still return before plan checks or transport access (src/scrydex/core/namespace.py:250-278). Use the written standard when it costs readability and record each cost. Runtime correctness comes first (.agents/skills/python-layout/SKILL.md:68-80).

Review imports, visibility, class attributes, member kind, comments and NumPy-style contracts separately. Keep a compliant declaration unchanged. Compare each existing `__all__` sequence, resolved binding, public signature including defaults and annotations, member kind, and model field set against the baseline. Include inherited public methods and documented subpackages. Internal changes spanning owners are serialized with their consumers. A newly required public rename, method conversion or export is a conflict to record.

In vision, use sibling imports while retaining all four runtime game modules and the union (src/scrydex/vision.py:4-40, tests/unit/test_surface.py:318-324). In storage, a direct translation of src/scrydex/storage/migrations/steps/v001_reject_pre_json_entities.py:10 still violates IMP003. The storage facade imports storage before migrations, storage imports migrations, and the migration initializer loads the registry, which loads steps (src/scrydex/storage/__init__.py:2-7, src/scrydex/storage/storage.py:16, src/scrydex/storage/migrations/__init__.py:38-41, src/scrydex/storage/migrations/registry.py:4-12). A step importing from the unfinished storage facade risks a cycle. It also needs `columns`, absent from that facade's export list. Retain the paired findings as exceptions where necessary. Stop and report an actual cycle under .agents/skills/import-organizing/SKILL.md:158-167. Do not move migration files merely to change import depth (tests/unit/storage/test_migrations.py:49-68).

No schema, payload, configuration or data conversion is involved. Callers keep their existing code. The expected costs are larger diffs, scoped checks, and time spent reading test intent. Keep mechanical commits separate from edits requiring judgment. Compare stripped ASTs for prose-only edits and ordinary ASTs for equivalent whitespace changes. Review embedded Python strings in the ledger harness as executable inputs.

### Validate the tools without changing the standard

Before seeing the area's diagnostics, the reviewer reads the complete assigned modules and tests against the applicable sections of all four skill texts. Compare by location and rule. Agreement confirms a finding only after inspecting the code. Reproduce a script-only result before labeling it a false positive. Classify a reviewer-only result as a missed mechanical check, an intentionally manual rule or an unclear requirement. Reuse the recorded good and bad samples for unchanged rules. Probe only new discrepancies or missing coverage during implementation. For each confirmed discrepancy keep a minimal input, expected and actual output, command and matching control with the review evidence. Avoid adding tooling fixtures to the SDK suite.

The orchestrator alone consolidates **area, rule, category, path and line, evidence, proposed action and disposition**. Categories include violations, false positives, misses, unclear rules, new standards and readability costs. Record the harder-to-read form and why it costs clarity even when required. A proposed convention needs a concrete example, a counterexample and a feasible check or a reason to keep it manual. For example, review whether references in plain comments warrant a repository-path check, with API routes as negative controls. Submit discoveries for later approval.

### Alternatives and exclusions

- Leaving the tree as it stands preserves behavior but leaves confirmed violations and invisible gaps. A formatter or wholesale Ruff sort would erase mandated alignment or ordering. A script-only sweep would miss the AST candidates in §1.
- Keep the four skills and their scripts fixed across the comparison. Changing a checker mid-sweep would change the baseline. Keep proposed fixes and regression samples in the findings for separate work.
- Exclude features, unrelated bug fixes, architecture changes, new standards, CI settings, examples, non-Python fixtures and live payload refresh. None is required to standardize the requested Python trees. Report the external Ruff failures and ledger issue separately. No rule relaxation, blanket ignores, skipped cases or weaker assertions.

## §4 - Upgrade Roadmap

### Completed work retained

The historical baseline (1) belongs to §1. Logging (2), shared fixtures (3), offline integration and ledger (4), and exceptions and utilities (5a) landed sequentially. Keep their commits and evidence in progress.md. No new pilot, rule decision or baseline run.

### Execution order and cost

Start with 5b in the existing checkout after approval. Read the entries in order. Keep historical IDs so earlier commits and attempts remain traceable. Each estimate is thousands of fresh input plus output tokens. The 32 implementation phases total 901k and the independent review adds 80k. **Estimated total 981k, with ±50% uncertainty**, excluding cached input, orchestration, integration and retries. This assumes one scoped reading and short results. Earlier completed implementation workers used 65–89k each. Check actual usage after 5b before relying on the estimates. Configuration, events, repositories, Pokémon resources and final review carry the largest estimates.

| Group | Why the phases can overlap |
|---|---|
| A | Models import lib. Query expressions import errors. Both dependencies are complete. |
| B | API and images read stable configuration. Events use stable lib and models. Account changes wait for the group. |
| C | Gundam, Riftbound and the MTG tables use separate files after shared resources stabilize. |
| D | MTG and Lorcana run against isolated copies of the same language tests. One Piece table edits share no files. |
| E | One Piece runtime and Pokémon variants have separate owners. Pokémon language review waits for MTG and Lorcana. |

Use at most three isolated worktrees, processes, caches, temporary roots and copied databases. Keep fixtures, payloads and shared tests read-only outside their assigned phase. Serialize on shared writes, interface changes or uncertain isolation. After merging a group, run the union of affected gates once against its common starting SHA. Deduplicate test paths. Include `python -m pytest -q tests/unit/core/test_cards.py tests/unit/models/test_tcg_models.py` for game groups.

Try reusing one worker for 7d then 7e only if the storage context remains small. Record and verify 7d before handing over 7e. Compare actual combined usage with 61k. Keep distinct commits, attempts and gates. Stop reuse on failure, interruption or a decision. Never batch final review.

### Shared procedure

Use dev Python and one PowerShell session at checkout root. Run the entry’s assignments, then setup. Verify branch and start against progress. Only $files may change.

1. Review every owned file once before diagnostics. In .agents/skills read applicable SKILL.md sections for python-layout (Alignment through Properties), docstring-writing (Coverage and relevant rules), import-organizing (Checklist) and naming-conventions (Visibility through Member kind). Check nested commas, tests, import order, overrides and suppressions.
2. Compare $layout and $docs by line and rule. Reuse controls. Reproduce new discrepancies. Fix confirmed issues only. Preserve behavior, exports, signatures, fields, fixtures and assertions. No live calls or autoformat.
3. Tables allow whitespace only. Block on other violations. Separate mechanical and judgment commits in review mode. Repeat affected diagnostics and verify before committing. Stop for regressions, scope conflicts, false assumptions or destructive steps.

### Shared gates

**Setup** — block on errors, scope drift or unexpected edits.

```powershell
git status --short --branch
$start = git rev-parse HEAD
$env:PYTHONPATH = (Resolve-Path src).Path
$files = @(git ls-tree -r --name-only 8bfa45a -- @paths | Where-Object { $_.EndsWith('.py') -and $_ -notin $exclude })
if ($LASTEXITCODE -ne 0 -or $files.Count -ne $expected) { throw 'Check scope against progress' }
if ($mode -eq 'review') {
    $base = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
    git archive --format=zip -o "$base.zip" $start -- @files
    Expand-Archive "$base.zip" $base
}
```

**After review** check both exits. Explain all residuals. Tool errors block.

```powershell
python .agents/skills/python-layout/scripts/check_style.py --strict @files | Tee-Object -Variable layout | Select-Object -Last 10
python -I .agents/skills/docstring-writing/scripts/lint_docs.py @files | Tee-Object -Variable docs | Select-Object -Last 1
```

**Verify** exact table ASTs and equivalent review ASTs ignoring docstrings. Justify intentional differences. Require clean lint, import, tests and diff with only documented skips.

```powershell
if ($mode -eq 'table') {
    python -c "import ast,pathlib,subprocess,sys; tree=lambda b:ast.dump(ast.parse(b)); assert all(tree(subprocess.check_output(['git','show',sys.argv[1]+':'+f]))==tree(pathlib.Path(f).read_bytes()) for f in sys.argv[2:])" $start @files
} else {
    python -I .agents/skills/docstring-writing/scripts/astcheck.py $base . @files
}
python -m ruff check @files
python -c "import $module"
python -m pytest -q @suite
git diff --check $start -- @files
```

**Return** status, SHA or diff, environment, scoped results, deviations, blockers and downstream effects. Include findings by path, line, rule and disposition or none. Give readability costs, suggested rules and discrepancy input, control, command, expected and actual results.

### Phase 5b — Shared enums

Order 1 · Depends on 5a · sequential · 25k tokens
Tier mid to preserve alias identity during the interrupted review.

**Steps and gate** — Resume the 17 pending edits at 8bfa45a. Inspect `git diff -- src/scrydex/lib tests/unit/lib` first. Keep the pending edits and reuse the earlier manual review where documented. Finish contracts and imports for all 21 files. Preserve enum order, aliases, values and game re-export identity across 221 cases.

```powershell
$paths = @('src/scrydex/lib', 'tests/unit/lib')
$exclude = @()
$expected = 21
$mode = 'review'
$module = 'scrydex.lib'
$suite = @('tests/unit/lib')
```

### Phase 5c — Shared models

Order 2 · Depends on 5b · parallel A with 5d · 36k tokens
Tier mid to distinguish inherited fields from class attributes.

**Steps and gate** — Check inheritance, null lists, image fields and serialization against six games and 528 cases.

```powershell
$paths = @('src/scrydex/models', 'tests/unit/models')
$exclude = @()
$expected = 15
$mode = 'review'
$module = 'scrydex.models'
$suite = @('tests/unit/models')
```

### Phase 5d — Query expressions

Order 3 · Depends on 5b · parallel A with 5c · 32k tokens
Tier mid to preserve escaping and operator precedence.

**Steps and gate** — Trace escaping, operator grouping and parameter order.

```powershell
$paths = @('src/scrydex/query/lucene.py', 'src/scrydex/query/terms.py', 'src/scrydex/query/query.py', 'tests/unit/query/test_lucene.py', 'tests/unit/query/test_terms.py', 'tests/unit/query/test_params.py')
$exclude = @()
$expected = 6
$mode = 'review'
$module = 'scrydex.query'
$suite = @('tests/unit/query')
```

### Phase 5e — Query execution

Order 4 · Depends on 5d, 5c · sequential · 32k tokens
Tier mid to check local and remote routing equivalence.

**Steps and gate** — Check SQL matching and local versus remote routing across 209 cases.

```powershell
$paths = @('src/scrydex/query/__init__.py', 'src/scrydex/query/results.py', 'src/scrydex/query/sql.py', 'tests/unit/query/test_local.py', 'tests/unit/query/test_results.py', 'tests/unit/query/test_routing.py', 'tests/unit/query/test_card_search.py', 'tests/unit/query/test_resource_search.py')
$exclude = @()
$expected = 8
$mode = 'review'
$module = 'scrydex.query'
$suite = @('tests/unit/query')
```

### Phase 6a — Configuration

Order 5 · Depends on 5e · sequential · 39k tokens
Tier mid to protect secret handling and precedence.

**Steps and gate** — Check precedence, disabled storage and images, secret exclusion and generated JSON in 82 cases.

```powershell
$paths = @('src/scrydex/config', 'tests/unit/config')
$exclude = @()
$expected = 11
$mode = 'review'
$module = 'scrydex.config'
$suite = @('tests/unit/config')
```

### Phase 6b — HTTP transport

Order 6 · Depends on 6a · parallel B with 6d, 8a · 32k tokens
Tier mid to trace request keys and retry timing.

**Steps and gate** — Check keys, retries, status mapping, response types and the utils path reference in 50 offline cases.

```powershell
$paths = @('src/scrydex/api', 'tests/unit/api')
$exclude = @()
$expected = 7
$mode = 'review'
$module = 'scrydex.api'
$suite = @('tests/unit/api')
```

### Phase 6d — Event handling

Order 7 · Depends on 6a · parallel B with 6b, 8a · 39k tokens
Tier mid to preserve override and dispatch behavior.

**Steps and gate** — Check dispatch overrides, frozen models and receiver behavior in 43 cases. Inspect both set and outer call closers in models.py.

```powershell
$paths = @('src/scrydex/events', 'tests/unit/events')
$exclude = @()
$expected = 7
$mode = 'review'
$module = 'scrydex.events'
$suite = @('tests/unit/events')
```

### Phase 8a — Images

Order 8 · Depends on 6a · parallel B with 6b, 6d · 23k tokens
Tier mid to check cache and download ordering.

**Steps and gate** — Check offline downloads, paths, cache hits and independence from game models.

```powershell
$paths = @('src/scrydex/images.py', 'tests/unit/test_images.py')
$exclude = @()
$expected = 2
$mode = 'review'
$module = 'scrydex.images'
$suite = @('tests/unit/test_images.py')
```

### Phase 6c — Account plans

Order 9 · Depends on 6b, 6d, 8a · sequential · 21k tokens
Tier mid to verify plan refusal and guarded imports.

**Steps and gate** — Check host suppressions and refusal before transport in 19 cases. Preserve guarded core imports.

```powershell
$paths = @('src/scrydex/account', 'tests/unit/account')
$exclude = @()
$expected = 6
$mode = 'review'
$module = 'scrydex.account'
$suite = @('tests/unit/account')
```

### Phase 7a — Migration loading

Order 10 · Depends on 6c · sequential · 32k tokens
Tier high for cross-package cycle and registry risk.

**Steps and gate** — Trace storage initialization through registry and steps for cycles. Keep step paths and document each of seven paired IMP001/003 exceptions if required. Verify registration, upgrade and rollback.

```powershell
$paths = @('src/scrydex/storage/migrations', 'tests/unit/storage/test_migrations.py')
$exclude = @()
$expected = 13
$mode = 'review'
$module = 'scrydex.storage'
$suite = @('tests/unit/storage/test_migrations.py')
```

### Phase 7b — Stored entities

Order 11 · Depends on 7a · sequential · 36k tokens
Tier mid to check persisted keys and include semantics.

**Steps and gate** — Check entity keys, SQL, include propagation and freshness.

```powershell
$paths = @('src/scrydex/storage/repositories/base.py', 'src/scrydex/storage/repositories/cards.py', 'src/scrydex/storage/repositories/includes.py', 'tests/unit/storage/test_entities.py', 'tests/unit/storage/test_includes.py')
$exclude = @()
$expected = 5
$mode = 'review'
$module = 'scrydex.storage'
$suite = @('tests/unit/storage/test_entities.py', 'tests/unit/storage/test_includes.py', 'tests/unit/storage/test_repositories.py')
```

### Phase 7c — Other repositories

Order 12 · Depends on 7b · sequential · 38k tokens
Tier mid to preserve expiry and SQL comparisons.

**Steps and gate** — Check coverage keys, replay, expiry, products and expansion records.

```powershell
$paths = @('src/scrydex/storage/repositories/__init__.py', 'src/scrydex/storage/repositories/coverage.py', 'src/scrydex/storage/repositories/expansions.py', 'src/scrydex/storage/repositories/products.py', 'src/scrydex/storage/repositories/responses.py', 'tests/unit/storage/test_coverage.py', 'tests/unit/storage/test_fresh_filter.py', 'tests/unit/storage/test_repositories.py')
$exclude = @()
$expected = 8
$mode = 'review'
$module = 'scrydex.storage'
$suite = @('tests/unit/storage/test_coverage.py', 'tests/unit/storage/test_fresh_filter.py', 'tests/unit/storage/test_repositories.py')
```

### Phase 7d — Storage facade

Order 13 · Depends on 7c · sequential · 27k tokens
Tier mid to review connection and schema initialization.

**Steps and gate** — Check connection lifetime, cold migration loading and schema identity.

```powershell
$paths = @('src/scrydex/storage/__init__.py', 'src/scrydex/storage/storage.py', 'tests/unit/storage/test_schema.py')
$exclude = @()
$expected = 3
$mode = 'review'
$module = 'scrydex.storage'
$suite = @('tests/unit/storage/test_schema.py', 'tests/unit/storage/test_migrations.py')
```

### Phase 7e — Storage manager

Order 14 · Depends on 7d · sequential · 34k tokens
Tier mid to check pruning and replay order.

**Steps and gate** — Check pruning, replay and local reads across 207 cases.

```powershell
$paths = @('src/scrydex/storage/manager.py', 'tests/unit/storage/test_manager.py')
$exclude = @()
$expected = 2
$mode = 'review'
$module = 'scrydex.storage'
$suite = @('tests/unit/storage')
```

### Phase 8b — Core client

Order 15 · Depends on 7e · sequential · 31k tokens
Tier mid to preserve client lifetimes and visibility.

**Steps and gate** — Keep core and justified visibility exceptions. Check six clients, lifecycle and the two sealed-product skips.

```powershell
$paths = @('src/scrydex/core/__init__.py', 'src/scrydex/core/client.py', 'tests/unit/core/test_client.py', 'tests/unit/core/test_tcg_clients.py')
$exclude = @()
$expected = 4
$mode = 'review'
$module = 'scrydex.core'
$suite = @('tests/unit/core/test_client.py', 'tests/unit/core/test_tcg_clients.py', 'tests/unit/account')
```

### Phase 8c — Namespaces

Order 16 · Depends on 8b · sequential · 32k tokens
Tier mid to verify cache hits precede plan checks.

**Steps and gate** — Trace cache hits before plan reads, coverage scopes and local refusals.

```powershell
$paths = @('src/scrydex/core/namespace.py', 'tests/unit/core/test_coverage_scopes.py')
$exclude = @()
$expected = 2
$mode = 'review'
$module = 'scrydex.core'
$suite = @('tests/unit/core/test_coverage_scopes.py', 'tests/unit/core/test_cards.py', 'tests/unit/account')
```

### Phase 8d — Resource collection

Order 17 · Depends on 8c · sequential · 31k tokens
Tier mid to preserve lazy iteration and forwarding.

**Steps and gate** — Verify iteration, local replay, query forwarding and pagination.

```powershell
$paths = @('src/scrydex/core/resource.py', 'tests/unit/core/test_collection.py')
$exclude = @()
$expected = 2
$mode = 'review'
$module = 'scrydex.core'
$suite = @('tests/unit/core/test_collection.py', 'tests/unit/query/test_resource_search.py')
```

### Phase 8e — Game resources

Order 18 · Depends on 8d · sequential · 33k tokens
Tier mid to check streaming and resource limits.

**Steps and gate** — Preserve six-game cases, limit assertions and streaming in 377 cases. Correct the stale comment in test_cards.

```powershell
$paths = @('src/scrydex/core/cards.py', 'src/scrydex/core/expansions.py', 'src/scrydex/core/products.py', 'tests/unit/core/test_cards.py', 'tests/unit/core/test_expansions.py', 'tests/unit/core/test_mtg_streaming.py', 'tests/unit/core/test_mtg_expansion_streaming.py')
$exclude = @()
$expected = 7
$mode = 'review'
$module = 'scrydex.core'
$suite = @('tests/unit/core')
```

### Phase 9a — Gundam

Order 19 · Depends on 8e · parallel C with 9b, 10k · 22k tokens
Tier mid to verify keyword serialization.

**Steps and gate** — Check effect keyword whitespace, enum spellings and recorded validation.

```powershell
$paths = @('src/scrydex/gundam')
$exclude = @()
$expected = 20
$mode = 'review'
$module = 'scrydex.gundam'
$suite = @('tests/unit/models/test_tcg_models.py', 'tests/unit/test_surface.py')
```

### Phase 9b — Riftbound

Order 20 · Depends on 8e · parallel C with 9a, 10k · 21k tokens
Tier mid to review vision and supertype bindings.

**Steps and gate** — Preserve supertype identity, vision bindings and recorded validation.

```powershell
$paths = @('src/scrydex/riftbound')
$exclude = @()
$expected = 17
$mode = 'review'
$module = 'scrydex.riftbound'
$suite = @('tests/unit/models/test_tcg_models.py', 'tests/unit/test_surface.py')
```

### Phase 10k — MTG enum tables

Order 21 · Depends on 8e · parallel C with 9a, 9b · 21k tokens
Tier low for table layout verified by AST equality.

**Steps and gate** — Replace tabs with aligned spaces and trim trailing blanks. Preserve all member names, order and literals.

```powershell
$paths = @('src/scrydex/mtg/enums')
$exclude = @('src/scrydex/mtg/enums/__init__.py')
$expected = 8
$mode = 'table'
$module = 'scrydex.mtg'
$suite = @('tests/unit/models/test_tcg_models.py')
```

### Phase 10a — MTG runtime

Order 22 · Depends on 10k, 9a, 9b · parallel D with 10b, 11t · 22k tokens
Tier mid to check language identity and streaming.

**Steps and gate** — Check language identity, model validation and streaming.

```powershell
$paths = @('src/scrydex/mtg/__init__.py', 'src/scrydex/mtg/client.py', 'src/scrydex/mtg/enums/__init__.py', 'src/scrydex/mtg/namespace.py', 'src/scrydex/mtg/params.py', 'src/scrydex/mtg/models')
$exclude = @()
$expected = 11
$mode = 'review'
$module = 'scrydex.mtg'
$suite = @('tests/unit/models/test_tcg_models.py', 'tests/unit/test_surface.py', 'tests/unit/pokemon/test_languages.py', 'tests/unit/core/test_mtg_streaming.py', 'tests/unit/core/test_mtg_expansion_streaming.py')
```

### Phase 10b — Lorcana

Order 23 · Depends on 10k, 9a, 9b · parallel D with 10a, 11t · 21k tokens
Tier mid to preserve unsupported language behavior.

**Steps and gate** — Check unsupported language refusal and validation.

```powershell
$paths = @('src/scrydex/lorcana')
$exclude = @()
$expected = 21
$mode = 'review'
$module = 'scrydex.lorcana'
$suite = @('tests/unit/models/test_tcg_models.py', 'tests/unit/test_surface.py', 'tests/unit/pokemon/test_languages.py')
```

### Phase 11t — One Piece tables

Order 24 · Depends on 10k, 9a, 9b · parallel D with 10a, 10b · 18k tokens
Tier low for table layout verified by AST equality.

**Steps and gate** — Replace tabs with aligned spaces and remove trailing blanks. Preserve member order and serialized values.

```powershell
$paths = @('src/scrydex/one_piece/enums/variant.py', 'src/scrydex/one_piece/enums/subtype.py', 'src/scrydex/one_piece/enums/tag.py')
$exclude = @()
$expected = 3
$mode = 'table'
$module = 'scrydex.one_piece'
$suite = @('tests/unit/one_piece', 'tests/unit/test_surface.py')
```

### Phase 11a — One Piece runtime

Order 25 · Depends on 10a, 10b, 11t · parallel E with 11v · 24k tokens
Tier mid to check sealed product and cache semantics.

**Steps and gate** — Check sealed product pagination, expansion coverage and cached reads in 15 product cases.

```powershell
$paths = @('src/scrydex/one_piece', 'tests/unit/one_piece')
$exclude = @('src/scrydex/one_piece/enums/variant.py', 'src/scrydex/one_piece/enums/subtype.py', 'src/scrydex/one_piece/enums/tag.py')
$expected = 21
$mode = 'review'
$module = 'scrydex.one_piece'
$suite = @('tests/unit/one_piece', 'tests/unit/models/test_tcg_models.py', 'tests/unit/test_surface.py')
```

### Phase 11v — Pokémon variants

Order 26 · Depends on 10a, 10b, 11t · parallel E with 11a · 20k tokens
Tier low for table layout verified by AST equality.

**Steps and gate** — Align assignment groups with spaces, trim blank lines and check comment banners. Preserve all variant spellings.

```powershell
$paths = @('src/scrydex/pokemon/enums/variant.py')
$exclude = @()
$expected = 1
$mode = 'table'
$module = 'scrydex.pokemon'
$suite = @('tests/unit/pokemon/test_enums.py')
```

### Phase 11b — Pokémon types

Order 27 · Depends on 11a, 11v · sequential · 31k tokens
Tier mid to preserve model fields and language identities.

**Steps and gate** — Check fields, aliases and shared languages against frozen MTG and Lorcana.

```powershell
$paths = @('src/scrydex/pokemon/enums', 'src/scrydex/pokemon/models', 'tests/unit/pokemon/test_enums.py', 'tests/unit/pokemon/test_models.py', 'tests/unit/pokemon/test_languages.py')
$exclude = @('src/scrydex/pokemon/enums/variant.py')
$expected = 30
$mode = 'review'
$module = 'scrydex.pokemon'
$suite = @('tests/unit/pokemon/test_enums.py', 'tests/unit/pokemon/test_models.py', 'tests/unit/pokemon/test_languages.py', 'tests/unit/models/test_tcg_models.py')
```

### Phase 11c — Pokémon listings

Order 28 · Depends on 11b · sequential · 30k tokens
Tier mid to verify snapshot and repository ordering.

**Steps and gate** — Check snapshot identity, cache keys, include propagation and listing order.

```powershell
$paths = @('src/scrydex/pokemon/listings.py', 'src/scrydex/pokemon/repository.py', 'tests/unit/pokemon/test_listings.py', 'tests/unit/pokemon/test_repository.py')
$exclude = @()
$expected = 4
$mode = 'review'
$module = 'scrydex.pokemon'
$suite = @('tests/unit/pokemon/test_listings.py', 'tests/unit/pokemon/test_repository.py')
```

### Phase 11d — Pokémon resources

Order 29 · Depends on 11c · sequential · 37k tokens
Tier mid to preserve pagination and filter propagation.

**Steps and gate** — Verify pagination, product filters and resource limits in 96 cases. Correct the stale comment without touching limit assertions.

```powershell
$paths = @('src/scrydex/pokemon/__init__.py', 'src/scrydex/pokemon/client.py', 'src/scrydex/pokemon/namespace.py', 'src/scrydex/pokemon/params.py', 'tests/unit/pokemon/test_resources.py', 'tests/unit/pokemon/test_products.py')
$exclude = @()
$expected = 6
$mode = 'review'
$module = 'scrydex.pokemon'
$suite = @('tests/unit/pokemon')
```

### Phase 12a — Combined clients

Order 30 · Depends on 11d · sequential · 21k tokens
Tier mid to verify shared storage lifetimes.

**Steps and gate** — Check six namespaces, constructor signatures, lifecycle and shared storage in 43 client cases.

```powershell
$paths = @('src/scrydex/clients', 'tests/unit/clients')
$exclude = @()
$expected = 5
$mode = 'review'
$module = 'scrydex.clients'
$suite = @('tests/unit/clients', 'tests/unit/core/test_tcg_clients.py')
```

### Phase 12b — Vision

Order 31 · Depends on 12a · sequential · 22k tokens
Tier mid to preserve runtime unions and lazy loading.

**Steps and gate** — Replace five absolute sibling imports with relative imports. Preserve the four runtime game dependencies, union identity and lazy loading.

```powershell
$paths = @('src/scrydex/vision.py', 'tests/unit/test_surface.py')
$exclude = @()
$expected = 2
$mode = 'review'
$module = 'scrydex.vision'
$suite = @('tests/unit/test_surface.py')
```

### Phase 12c — Package root

Order 32 · Depends on 12b · sequential · 18k tokens
Tier mid to check selective exports and import order.

**Steps and gate** — Check 100 ordered bindings, selective storage exports, query grouping, versions, examples and network refusal.

```powershell
$paths = @('src/scrydex/__about__.py', 'src/scrydex/__init__.py', 'tests/unit/test_examples.py', 'tests/unit/test_offline.py')
$exclude = @()
$expected = 4
$mode = 'review'
$module = 'scrydex'
$suite = @('tests/unit/test_examples.py', 'tests/unit/test_offline.py', 'tests/unit/test_surface.py')
```

### Phase final — Independent verification and review

Order 33 · 80k tokens. Depends on 12c and all integrated work, or no eligible work for a partial review. Sequential, high for cross-package contracts and CI attribution. Fresh reviewer writes only `.local/branches/code-standardization/report.md`. Never patch or commit.

1. Use the supplied primary paths for ignored records and workflow tools. Confirm the recorded integrated SHA and clean review checkout. Use the verified evidence.md, supplied §1 baseline and Done when, progress evidence and `git diff 6b44ed3 HEAD`. Reconcile all 299 files including quiet areas, exceptions, manual/script comparisons, good and bad probes, discrepancy controls, readability and proposed rules. Verify preservation of exports, signatures, fields, cases, assertions and coverage. Check the six recorded digests. The inventory reports a nonzero exit for the phase 2 private formatter change. Verify the exact class delta and investigate any other difference.
2. Run each distinct gate once independently from the checkout root in the Windows dev environment without credentials or live traffic. Use PowerShell, capture large outputs locally and compare summaries by area and rule. The inventory includes pytest collection. If temporary evidence is missing, recover it from saved artifacts or report the comparison unverified.

```powershell
git rev-parse HEAD
git diff --check 6b44ed3 HEAD
$env:PYTHONPATH='src'
$env:PYTHONHASHSEED='0'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$ev = Join-Path $env:TEMP 'scrydex-7b7ed3cf-0fb9-4080-9c51-8e30010370fc'
python "$ev/inventory.py" ("final-" + [guid]::NewGuid())
python "$ev/probes.py"
python .agents/skills/python-layout/scripts/test_checks.py
python -I .agents/skills/docstring-writing/scripts/test_lint_docs.py
python .agents/skills/naming-conventions/scripts/test_checks.py
python .agents/skills/python-layout/scripts/check_style.py --strict --format json src/scrydex tests
python -I .agents/skills/docstring-writing/scripts/lint_docs.py src/scrydex tests
python .agents/skills/naming-conventions/scripts/check_naming.py src/scrydex --strict --format json
python .agents/skills/import-organizing/scripts/check_imports.py src --root scrydex --isolated pokemon lorcana mtg gundam one_piece riftbound --json
python .agents/skills/naming-conventions/scripts/surface.py src/scrydex
python -m ruff check --select I,TID252 --statistics src/scrydex tests
python -m ruff check src tests examples
python -m mypy
python -m pytest tests/unit -q --cov --cov-report=term-missing --cov-fail-under=97
python -m coverage json -o "$env:TEMP/coverage-$([guid]::NewGuid()).json"
```

3. Require passing self-tests and probes, no new failures, clean naming, 100 root names, no unexplained residuals and no confirmed violations. I/TID252 is diagnostic. Check the raw coverage against 97.49280230326296% on matching Windows and enforce 97% everywhere. Match any ledger recurrence exactly. Verify hosted jobs for this SHA on ubuntu-latest 3.12 and 3.14 in .github/workflows/ci.yml with `python -m pip install -e ".[dev]"`, `ruff check src tests examples`, `mypy` and `pytest tests/unit -q --cov --cov-report=term-missing --cov-fail-under=97`. Require green jobs. Mark persistent example W505s or ledger failure blocked and unavailable jobs unverified.
4. Follow .agents/skills/dev-workflow/references/final-review.md and assets/report-template.md. Run `python .agents/skills/dev-workflow/scripts/verify_report.py .local/branches/code-standardization/report.md` and require exit 0. Return report path, status, failed or missing evidence and owner decisions. Only the owner merges.

## §5 - Risks and Open Questions

Changes to import order may expose cycles, and moving a chained expression can change when an exception occurs. Cold-import checks and review of evaluation order precede acceptance. Rewriting tests can accidentally alter fixture discovery, nested suites or credit limits. Compare collection and run the real ledger harness offline. The largest review risk is treating a zero count as evidence of complete conformance. Require the independent comparison even for quiet areas.

### Resolved owner decision

**The owner approved separate tooling work on 2026-12-17.** Keep the skills and scripts fixed throughout this refactor so the counts remain comparable. Collect reproducible good and bad cases for later repairs.

## Remarks

The measurements describe the local checkout. The hosted Ubuntu matrix and paid integration tests were not run. The ledger's isolated pass does not establish the source of the database warnings.
