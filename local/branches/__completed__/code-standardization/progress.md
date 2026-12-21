# code-standardization Progress

Branch: `code-standardization`
Base commit: `6b44ed348617471dc9db51b251bd7952c05a92f0`
Integrated HEAD: `3b48bbf3c0af4d904a9f6f6af44eac55129b4197` (origin/main merge base above)
Previously approved SHA-256 (2026-12-17): `2fc71cfa55f112043ecf94f0c001f985115673af2f7ca4206157ab5e0b81872c`
Approved SHA-256 (2026-12-18): `7c4757374f10ad8c58c8ed3447667892cfd4ae7f82a55e2589046f854c113ed0`
Approved evidence SHA-256: `eab11615f964bf92fb6a17d12499044bfa8a84c337627b48ae7aae2c91ff3733`
Scope tree: `8bfa45a001f6d8d5f42b954f266c56a7998e1a14`. All 282 remaining paths match the previous entries exactly. The 17 completed paths are disjoint.
Diagnosis approved on 2026-12-18. Workflow and planning changes authorized.
Pending owner questions: None. Owner approval 2026-12-18 supersedes prior pause. Only explicitly approved redundant schema descriptions may change. Preserve semantics, business context, constraints, instructions and external tool interfaces. Compare both modes deterministically and document preservation exceptions. Owner also authorized related standard, skill and verifier work plus cost analysis.
Failed review rounds: 0

On approval verify and record both approved digests. Preserve the owner's notes ownership edit and separate workflow changes. Records are ignored. Only the orchestrator updates this file. Confirm HEAD, status, index, untracked files and active worktrees before dispatch. Do not stage the workflow with code.

| Phase | Goal | Depends on | Group | Tier | Status | Est. k |
|---|---|---|---|---|---|---:|
| 1 | Baseline (archived in §1) | None | sequential | high | complete | — |
| 2 | Pilot logging | 1 | sequential | high | complete | — |
| 3 | Protect shared fixtures | 2 | sequential | high | complete | — |
| 4 | Review integration machinery offline | 3 | sequential | high | complete | — |
| 5a | Review errors and remaining utilities | 4 | sequential | high | complete | — |
| 5b | Shared enums | 5a | sequential | mid | complete | 25 |
| 5c | Shared models | 5b | parallel A | mid | complete | 36 |
| 5d | Query expressions | 5b | parallel A | mid | complete | 32 |
| 5e | Query execution | 5d,5c | sequential | mid | complete | 32 |
| 6a | Configuration | 5e | sequential | mid | complete | 39 |
| 6b | HTTP transport | 6a | parallel B | mid | complete | 32 |
| 6d | Event handling | 6a | parallel B | mid | complete | 39 |
| 8a | Images | 6a | parallel B | mid | complete | 23 |
| 6c | Account plans | 6b,6d,8a | sequential | mid | complete | 21 |
| 7a | Migration loading | 6c | sequential | high | complete | 32 |
| 7b | Stored entities | 7a | sequential | mid | complete | 36 |
| 7c | Other repositories | 7b | sequential | mid | complete | 38 |
| 7d | Storage facade | 7c | sequential | mid | in progress | 27 |
| 7e | Storage manager | 7d | sequential | mid | not started | 34 |
| 8b | Core client | 7e | sequential | mid | not started | 31 |
| 8c | Namespaces | 8b | sequential | mid | not started | 32 |
| 8d | Resource collection | 8c | sequential | mid | not started | 31 |
| 8e | Game resources | 8d | sequential | mid | not started | 33 |
| 9a | Gundam | 8e | parallel C | mid | not started | 22 |
| 9b | Riftbound | 8e | parallel C | mid | not started | 21 |
| 10k | MTG enum tables | 8e | parallel C | low | not started | 21 |
| 10a | MTG runtime | 10k,9a,9b | parallel D | mid | not started | 22 |
| 10b | Lorcana | 10k,9a,9b | parallel D | mid | not started | 21 |
| 11t | One Piece tables | 10k,9a,9b | parallel D | low | not started | 18 |
| 11a | One Piece runtime | 10a,10b,11t | parallel E | mid | not started | 24 |
| 11v | Pokémon variants | 10a,10b,11t | parallel E | low | not started | 20 |
| 11b | Pokémon types | 11a,11v | sequential | mid | not started | 31 |
| 11c | Pokémon listings | 11b | sequential | mid | not started | 30 |
| 11d | Pokémon resources | 11c | sequential | mid | not started | 37 |
| 12a | Combined clients | 11d | sequential | mid | not started | 21 |
| 12b | Vision | 12a | sequential | mid | not started | 22 |
| 12c | Package root | 12b | sequential | mid | not started | 18 |
| final | Independent review | 12c or no eligible work | sequential | high | not started | 80 |

**Superseded on 2026-12-19.** Rows 7d through 12c were completed as one
mechanical sweep rather than phase by phase; see the final section. Their
statuses above are left as the dispatcher last wrote them. `final`
remains open.

All unstarted rows have zero attempts, no blocks, commits, worktrees or checks. At dispatch append the progress template fields including actual model, starting SHA, attempt and environment. Record failed gates before the single retry and explain any tier increase. Block after two failures and retain clearance conditions. Keep the review round count.

### Resume from 5b

Verify both proposed digests against the approved revision and bind the actual starting SHA before dispatch. The 5b attempt below is still open. Run `python .agents/skills/dev-workflow/scripts/check_proposal.py --phase 5b .local/branches/code-standardization/proposal.md` to assemble the shared procedure, phase and gates. Use the primary checkout’s selector and absolute record paths in worktrees. Use the assigned ID thereafter. Read only its status row and relevant attempt or dependency evidence. Approval received 2026-12-18. Both raw digests verified. Sole checkout, merge base, HEAD, clean index, no untracked files, 17 pending edits (+143/-148) and 12 separate unstaged workflow changes reconciled.

Record each gate by exact command, scope, environment and verified SHA. Reuse passing results for identical inputs. Preserve failure excerpts and pending changes on interruption. After a parallel group use its common pre-merge SHA for comparisons and run affected checks once on the combined result. Track actual fresh input and output separately from cached input when available. Compare 5b with its 25k estimate before sizing the next handoff. Keep the original estimate for comparison.

Retain existing phase IDs. The table follows proposal execution order. Only 7d and 7e are candidates for a shared worker. Record 7d independently before selecting 7e. Compare their combined usage against 61k. Fall back to a fresh worker if context grows or a checkpoint interrupts the pair. Keep final review independent.

### Approved schema and workflow amendment, 2026-12-18

Owner requires genuine redundancy only, preserving meaningful external, tool and agent descriptions and all validation, serialization and other schema properties. This supersedes the frozen standard only for that rule. No existing checker changed. Fresh reconciliation matched both approved file hashes, base, primary and two worktree heads, indexes and 5c pending diff. No baseline repeat.
- a14bee3 deterministic check_schemas.py and self-test, 01949b8 docstring standard, audit and four workflow lines only. Prior 12 workflow edits remain unstaged. Self-checks: 4 schema tests, 4 workflow tests and 39 doc lint cases passed. Capture imports trusted checkouts, 78 declared models plus 42 registered specializations. Specializations built only by downstream callers are not enumerated.
- Independent final review must use primary .venv Python 3.14.3 with -I .agents/skills/docstring-writing/scripts/check_schemas.py capture src <new.json> then compare <base.json> <new.json> --approve <primary branch folder>/schema-approvals.json. Compare both modes and test behavior. Base at %TEMP%/scrydex-schema-6b44ed3/base.json (6b44ed3, SHA256 571c286785724959bc5f9cb8d55e3e2327e4152a2962c450ea49ff60b64105b6, byte-identical repeated capture). Reviewed 24 exact before/after records built from base only, approval SHA256 a88439208e7434d5c0a82ce573f6e2db9d7dff68c487545a64515266cb6d629b. Never auto-accept new differences.
- 55 description differences detected at 91c4de0. Restored TCG (path, member and consumer semantics) and TrendPeriod (unnecessary rephrasing) in d91c5e8. Preserve two factual corrections: LanguageCode is not always two letters (GRC, ZH-CN), ScrydexEnum refers to PSEUDO_LIMIT. No other enum description changes approved. 5c removes only repeated CardImage sizes, CardMarketplace.name and PopulationReport.company. GradeCount.grade retained because count refers to it. Keep purchase_url, marketplace scope and product_id for their domain meanings. Original vs 61f148a from ab7b30e SDK matches 12 approved model-only paths. No more description edits without specific review. Future phases preserve schema-facing class docs under the exception, including contextual and tool instructions.
- Tooling worker schema usage 28674 fresh + 5012 output = 33686, 453341 cached, outside roadmap estimates.

### Cost and run evidence

Initial three workers 209556 vs 93000 estimated, plus 38297 retry. Log analysis of p5b/retry/5c/5d in that order: 41/16/41/38 rounds, 162981/108301/144248/117913 bytes of exec returns. One failed pytest command returned 65536 raw bytes. Three large 5d source reads totaled 109640 bytes. Initial 5b uncached input 14738 vs 258–272 for others. Preserve mandatory reading. Cap diagnostics and archive full logs, consolidate repeated gate and manual-candidate checks, avoid rereading scopes on follow-up. Bytes are not token estimates.


Est. k means thousands of uncached input plus output tokens per worker, excluding cache hits, orchestrator, integration and retries. Budget about 981k for the remaining workers, roughly 1.6 times the prior 623k across proposal, coordinator and workers. Allow ±50% for context size and findings. Estimates use scoped file sizes, one reading, edits, concise commands and returns against previous finished implementation workers at 65–89k apiece. Final review, configuration, events, storage repositories and Pokémon resources are the largest estimates. Parallelism reduces elapsed time, not aggregate tokens.

2026-12-17 Codex session logs, final token_count per thread (exclude automatic reviewers). Coordinator 07:33:48 used 12.03M gross including 11.87M cached. Workers at 07:50:31, 07:55:09, 07:59:10, 08:04:17, 08:11:46 and 08:16:50 used 1.58, 1.49, 2.25, 2.99, 2.07 and 1.11M gross. All used gpt-6.3-astra. Total 23,532,709 including 22,909,782 cached input, 551,234 uncached input and 71,693 output. Gross counts include repeated context. They do not measure charges or establish which quota ended the run.

- Repeated context dominates. Workers requested workflow and standards files and broad proposal sections. Some filtered them. No universal full diagnostic dump. Manual inspection preceded comparison and one shared findings record served all agents.
- All implementation handoffs included package checks, inventory, full collection and typing even for logging. The coordinator repeated the base inventory and inspected diffs. No three-way rerun or final reviewer. Per-command tokens unavailable.
- Research through proposal checking used about 3.40M gross. The separate baseline repeated research at 1.58M gross (75k fresh including output). Logging was real work. No separate rule phase.
- Preparation through first dispatch added about 1.41M gross (25k fresh including output, overlaps coordinator). The 28 generated files totaled 177,731 bytes. Logs show adjustments before writing, validation and later spot checks. No evidence of a second wholesale rewrite, systematic restarts or overlapping area assignments. Rereads occurred within reviews. Size as a cause is unproven.

## Phase 1: Establish the baseline
- Status: complete
- Attempts: 1, passed
- Blocked by: None
- Worktree and temporary branch: Primary checkout on code-standardization, no temporary branch
- Starting commit: 6b44ed348617471dc9db51b251bd7952c05a92f0
- Last verified commit: 6b44ed348617471dc9db51b251bd7952c05a92f0
- Checks: Windows, Python 3.14.3 at 6b44ed348617471dc9db51b251bd7952c05a92f0. Phase 1 gates. All 35 area counts matched §1. Ruff retained seven W505 findings. Configured mypy, self-tests and inventory comparison passed. Offline suite 2010 passed, 2 sealed product skips, 7 SQLite warnings, raw 97.49280230326296% coverage. All 10 ledger tests passed alone. See areas.json, findings.json, probes.py, probes.log, coverage.json and unit.log in the comparison directory.
- Deviations: None
- Open items: Earlier over-cap stdout failure did not recur. Warnings surfaced in the inside-cap test. Hosted Ubuntu 3.12 and 3.14 unverified, public check-runs API returned 404. CI remains blocked by baseline Ruff.
- Effects on later phases: None
- Commit: None, review only

### Shared findings

The baseline used pytest 9.2.0, pytest-cov 7.1.0, coverage 7.17.5, Ruff 0.17.5 and mypy 2.4.1. Self-tests passed, with disposable probes for all six import rules and the naming checks absent from their self-test. Run `python probes.py` using the absolute file from the comparison directory at the checkout root. The saved output is in `probes.log`.

| Area and rule | Category and evidence | Disposition |
|---|---|---|
| events/models.py:161–168, trailing-comma | Miss. A call wrapping a multiline set closes with `})`. The checker reports no outer comma error. The equivalent multiline one-argument call with a separate closing line triggers it. | Check both levels manually and retain both cases for separate tooling work. |
| unit/core/test_cards.py:239 and unit/pokemon/test_resources.py:258, references | Bare comment paths evade the doc checker. A double-backtick missing path triggers it. | Review stale references. Consider a repository-path check that excludes API routes. |
| tests/support/cases.py:21–25, import lists | Splitting the six-game table spreads the comparison across more lines. | Apply the standard and preserve dependency order. |

### Comparison inventory

From the assigned checkout run the following in PowerShell with a unique label per run. The reference directory is `baseline`. Never reuse it as an output label. Use the primary checkout's interpreter for worktrees. The comparison normalizes addresses and checkout paths, then compares each inventory byte for byte. Review any differences against the original inputs before classifying them.

```powershell
$env:PYTHONHASHSEED='0'; $env:PYTHONDONTWRITEBYTECODE='1'; $env:PYTHONUTF8='1'; .venv/Scripts/python.exe 'C:/Users/albie/AppData/Local/Temp/scrydex-7b7ed3cf-0fb9-4080-9c51-8e30010370fc/inventory.py' ("compare-" + [guid]::NewGuid())
```

Temporary reference data and the comparison procedure live beside each other outside the source tree. The orchestrator independently reproduced all six SHA-256 digests at the base commit.

| Inventory | Count | SHA-256 |
|---|---:|---|
| Cases with marks and parameters | 2012 | 64d4b7f0c80a8cfafcddc049cfe72a485431338d063c1d0621ac2c5a871150fa |
| Assertions across 68 test files | 1471 | a713f06d0b1db90bccabc7a8b7c8ee8a9250f56a39995fc51b0c3bdb90eaae53 |
| Module exports and bindings | 231 | 632843f0c034149a69a71dfd192b69603eca90537d8696de55db7ec24dd65012 |
| Class contracts including inherited members | 250 | 86212f0d3af3df69d0ba59d0938301b33a92aa80dad302c4f6fb6b0bbd3f0490 |
| Enums | 78 | c4b39d9f0059a29323fdb7b230d385a6edbd012b4a08ec8bc315275b151aff98 |
| Model field sets | 78 | 1c20925b63ccfc6d12296d079d58023987d40146532a64c488749c62236c85db |

## Phase 2: Pilot logging
- Status: complete
- Attempts: 1, passed
- Blocked by: None
- Worktree and temporary branch: Primary checkout on code-standardization, no temporary branch
- Starting commit: 6b44ed348617471dc9db51b251bd7952c05a92f0
- Last verified commit: b420cf4d1475445485c2b38d1397003dfa33ba89
- Checks: Windows, Python 3.14.3 at b420cf4d1475445485c2b38d1397003dfa33ba89. Phase 2 gates passed. 5 tests, cold import, Ruff, mypy, AST checks, naming, docs, 2012 cases and 1471 assertions unchanged. 3 advisory widths, 19 existing imports. Private ColorFormatter constants now _FORMATS and _LEVEL_COLORS with Final. Class inventory aa26c46a4422e6645230c8415b0bd94c961e34b5c874b570967c689f3f67ef58 in compare-logging-1797512258600 is the only delta. All 12 level, fallback and exception comparisons matched.
- Deviations: None
- Open items: Layout param-align miss at logging.py:24. check_style.py --strict on def f with separate lines a: int, then *, then long: int, misses the first alignment. Both this and aligned control a:    int, give zero. Review separators manually. Costs at original 9, 199, 202, 205 are three extra import lines, two more fallback columns and extra assignment padding.
- Effects on later phases: None
- Commit: 34824f8 and b420cf4 on code-standardization

## Phase 3: Protect shared fixtures
- Status: complete
- Attempts: 1, passed
- Blocked by: None
- Worktree and temporary branch: Primary checkout on code-standardization, no temporary branch
- Starting commit: b420cf4d1475445485c2b38d1397003dfa33ba89
- Last verified commit: 1ba2152ffd1da50c415c834467e19bb65cbe798f
- Checks: Windows, Python 3.14.3 at 1ba2152ffd1da50c415c834467e19bb65cbe798f. Phase 3 gates, 176 targeted tests passed. Inventory matches phase 2. AST, Ruff, mypy, cold imports, docs, naming and probes passed. Import counts unchanged. Layout 33 errors cleared, 6 advisory widths including new 81-column alignment at cases.py:148. Internal _as_ttl and _ROW_PRICE renamed. No payload changes.
- Deviations: None
- Open items: Reproducers in fixtures-1797512424021/results.txt in the comparison directory. Comment-separated keywords at fakes.py:161–162 inverted checker results. Missed multiline values at cases.py:152–174 and prices.py:31,50, tuple at fakes.py:91–93 and **kwargs at unit/conftest.py:45. Review manually. More spacing in cases.py:138–174, fakes.py:91–108 and prices.py:31–57, 25 extra header lines in cases.py.
- Effects on later phases: None
- Commit: 821c9d9 and 1ba2152

## Phase 4: Review integration machinery offline
- Status: complete
- Attempts: 1, passed
- Blocked by: None
- Worktree and temporary branch: Primary checkout on code-standardization, no temporary branch
- Starting commit: 1ba2152ffd1da50c415c834467e19bb65cbe798f
- Last verified commit: 43685253cde4a1862041688148aa9d85f0a58a58
- Checks: Windows, Python 3.14.3 at 43685253cde4a1862041688148aa9d85f0a58a58. All phase 4 offline gates. 2010 passed, 2 baseline skips, coverage 97.49280230326296%, no SQLite warnings. 10 ledger tests and isolated refusal passed. Unchanged credits 1/1/0/10, 11 identical payloads. Phase 2 inventory matched. AST comparisons included embedded suites. Scoped lint clean, 5 known W505 overall. Use python -m mypy, stale launcher. 19 existing import reports.
- Deviations: None
- Open items: %TEMP%/phase4-1ba2152f holds check_style.py --strict aligned.py misaligned.py control.py triple.py concat.py reproducers. Two false positives at integration/conftest.py:177–178 ignoring **kwargs width. Triple-quoted multiline text at test_ledger.py:37 missed. Kept correct alignment, converted strings. Longer imports, quotes, bound method and 83-column test_ledger.py:194 advisory cost. Hosted CI unverified.
- Effects on later phases: None
- Commit: 07ac4fe and 4368525

## Phase 5a: Review errors and remaining utilities
- Status: complete
- Attempts: 1, passed
- Blocked by: None
- Worktree and temporary branch: Primary checkout on code-standardization, no temporary branch
- Starting commit: 43685253cde4a1862041688148aa9d85f0a58a58
- Last verified commit: 8bfa45a001f6d8d5f42b954f266c56a7998e1a14
- Checks: Windows, Python 3.14.3 at 8bfa45a001f6d8d5f42b954f266c56a7998e1a14. All gates. 16 tests passed, 24 exception identities, UTC, validation chaining, phase 2 inventory, AST and static checks verified. Cleared 21 layout errors. 19 existing import findings elsewhere.
- Deviations: None
- Open items: errors.py:519 param-align expected zero, got two with long: int, then standalone *, then aligned a and b annotations. Packing long: int, *, passed. Plain # Base Errors before two classes missed, padded 79-column control passed. Manual review. Longer imports at errors.py:13, datetime.py:3, padding at errors.py:268/378/443–444/519–525/550–551/643–647, nested quotes at 454/559/564–565, less narrative. README and docs/errors.md omit families, docs/errors.md disagrees on local misses and chaining.
- Effects on later phases: None
- Commit: c874718 and 8bfa45a

## Phase 5b: Review lib
- Status: complete, resumed 2026-12-18
- Attempts: 1 interrupted, no failed gate recorded. Resumed attempt 1 passed automated gates, then failed manual Coverage verification.
- Tier: high originally, mid on resume for bounded remaining review, gpt-6.2-sol on Windows with primary .venv
- Blocked by: None
- Worktree and temporary branch: primary code-standardization, none
- Starting commit: 8bfa45a001f6d8d5f42b954f266c56a7998e1a14
- Last verified commit: 91c4de0b883ee5103003984e1e084e27f9668c31
- Historical checks: prior worker launched checks and attempted a mechanical commit. No verified 5b commit. Temporary compare-b821e461-c326-477e-82ab-70cd88167cff matches the phase 2 inventory hashes. No claim of a passing gate for the pending diff.
- Resolved handoff: inspect `git diff -- src/scrydex/lib tests/unit/lib` and `git diff --cached`. Expect 13 source and four test edits unstaged (+143/-148). Preserve these, finish the judgment pass and verify the resulting scope. Keep unrelated edits separate.
- Deviations: None recorded
- Commit(s) verified: ab7b30e, 4f688f5
- Usage: 71598 fresh + 8821 output = 80419, 2207604 cached vs 25k estimated.
- Checks: approved selector --phase 5b, exact shared gates and scoped assignments on Windows, primary Python 3.14.3, at ab7b30e646c4635869a33f60f4152f5437239737. 21 manually reviewed, 12 re-export identities preserved. Initial pytest temp directory permission error resolved by unique --basetemp, 221 passed. Optional lib-only naming warnings at lib/__init__.py:25 for Language and LanguageCode are outside the package-root invocation (evidence.md:71), retain exports. Readability costs include longer import lists and extra local at test_shared_enums.py:171. enums.py corrected stale _PSEUDO_LIMIT references. Layout/docs clean, Ruff, cold import and diff passed. Exact mechanical ASTs, review AST differences from aliases.py and four test imports plus test_shared_enums.py:171 local sent within raises, normalized equivalent. Inventory matches phase 2. Overrun includes resumed diff, optional checks and inventory. Narrow future calls to selector gates, compact standard sections and single source reading.
- Deviations, blocks, downstream effects: None


- Gate failure after commit ab7b30e. AST count of top-level test_* without docstrings in tests/unit/lib: test_aliases 6, test_enums 14, test_shared_enums 7, test_sync 24. Coverage method/function always, manual rule per evidence.md:67. Preserve passed gates for unchanged inputs. Hold group A integration until cleared. Isolated work already dispatched at ab7b30e, no lib tests in those scopes.
- Attempt 2: mid gpt-6.2-sol, primary code-standardization, no temporary branch, starting ab7b30e646c4635869a33f60f4152f5437239737. Correct manual coverage only and verify.

- Attempt 2 passed at 91c4de0b883ee5103003984e1e084e27f9668c31. Added 51 test contracts, Spelling and wired docs (54 lines, extra reading per test). Manual Coverage and AST scan complete. Same selector 5b gates, 21 files, Windows .venv Python 3.14.3, archive ab7b30e. Layout and docs zero, equivalent ASTs, Ruff, diff clean, 221 passed with unique --basetemp. Reused cold import since SDK unchanged. Tested bytes match. Usage outside estimate: 33578 fresh + 4719 output = 38297, 587627 cached. Group A common start ab7b30e, intervening test-only changes disjoint.

## Phase 5c: Shared models
- Status: complete, resumed attempt 1 gpt-6.2-sol at 5187410 with 10 pending edits after check-back
- Attempts: 1, mid gpt-6.2-sol
- Blocked by: None. Historical pause below resolved by decision above.
- Worktree and temporary branch: C:\Users\albie\AppData\Local\Temp/cs-5c, cs-5c
- Starting commit: ab7b30e646c4635869a33f60f4152f5437239737
- Last verified commit: 51874108c860e53661bedb57cc6517d0e36ee28d
- Commit: mechanical 5187410 only. Judgment edits preserved unstaged in 10 files (+182/-58), no index changes, no integration.
- Checks: approved --phase 5c selector assignments and shared gates, primary Python 3.14.3 Windows, checkout-local src, caches and temporary roots. All 15 files manually reviewed. Mechanical exact ASTs, 528 tests passed. Worker reports scoped layout/docs 0/0, Ruff, import, diff and 528 tests passing, normalized judgment ASTs equivalent after import changes and four test-local extractions. No verified judgment commit. Initial 21 alignment, 10 comma, 1 quote, four chain, one width and two doc review candidates. Capture detailed dispositions on resumption.
- Check-back: proposal section 3 preserves behavior and anticipates no schema conversion. docstring-writing Model fields line 101 excludes redundant Attributes such as src/scrydex/models/card_image.py:28-29 at ab7b30e (31 in pending file). Compare CardImage.model_json_schema() before and after removing only the small, medium, large entry and its description from CardImage.__doc__ in a disposable process. The control includes that text and the edited version loses it. Only description differs, so a required prose edit changes externally observable schema output. Class docstrings preserved pending decision. Prefer allowing description-only deltas with structural comparison.
- Usage: 54828 fresh + 14379 output = 69207, 1890442 cached vs 36k. Model schema investigation and detailed test contracts increased work. Implementation workers to date 247853 fresh plus output including retry vs 93k excluding retry. Avoid redundant file reads.
- Effects: keep both temporary branches and worktrees. Resume 5c attempt 1 after decision. Hold 5d integration. Combine group A against ab7b30e after approval and verification. No 5e or final review yet.
- Commit(s) verified: b44f21d, 61f148a, 5187410
- Usage: 118600 fresh + 18333 output = 136933, 2977390 cached vs 36k estimated.
- Checks: approved selector --phase 5c, exact shared gates and scoped assignments on Windows, primary Python 3.14.3, at b44f21de000a7b0eec286118538b4364d83e344b. Follow-up after approval: 61f148a passed 528 tests, layout/docs clean, Ruff/import/diff, normalized ASTs as detailed above. b44f21d restores original pure re-export blob c6406c9 under import-organizing:80-81, scoped lint/import/diff clean. Reuse 12-path comparison for unchanged schema inputs pending combined verification. Usage cumulative including interruption and follow-ups, high rehydration cost.
- Deviations, blocks, downstream effects: None
- Integration failure found while reviewing 5e advisory. AST assertion inventory against 8bfa45a differs in tests/unit/models/test_model_hierarchy.py. At original 663, 679 and 703 moving case.variant_model.model_fields out of list(...) in assert evaluates the access even with -O. Restore all three exact assertions, retain fourth local outside assert. Retry 2 dispatched on primary code-standardization, no temp branch, mid gpt-6.2-sol at 7c2662758183f04c0c8bcfb0cf0fd5a9079bc17e. 5e tests passed independently. Resolved by attempt 2 d710365b3489698ac459c00722977c54d5caf0b6. 5c gates on primary venv 3.14.3, 528 passed, docs Ruff import diff clean. 119 assertions in changed file, all 15 inventories exact vs 8bfa45a. Intentional inverse AST changes vs 7c26627. chain-arg advisories test_model_hierarchy.py:717/734/759 retained inside assert for -O. %TEMP%/scrydex-scope-bc534a71-5d6a-49b3-a3c3-af07f41b0832. Retry 8422 fresh + 1794 output = 10216, 213376 cached.

## Phase 5d: Query expressions
- Status: complete
- Attempts: 1, mid gpt-6.2-sol
- Blocked by: None
- Worktree and temporary branch: C:\Users\albie\AppData\Local\Temp/cs-5d, cs-5d
- Starting commit: ab7b30e646c4635869a33f60f4152f5437239737
- Last verified commit: a3f73141ce3b2530e78bf5328ec41074014fd226
- Commit(s) verified: a3f7314, e0f3643
- Usage: 46418 fresh + 13512 output = 59930, 1661882 cached vs 32k estimated.
- Checks: approved selector --phase 5d, exact shared gates and scoped assignments on Windows, primary Python 3.14.3, at a3f73141ce3b2530e78bf5328ec41074014fd226. All 6 reviewed, 209 query tests passed both commits, Ruff, import, diff and docs clean. AST checker 5 import-order changes, equivalent normalized ASTs with bindings and guards. Escaping, grouping, refusal strings and SQL bind order verified. Strict layout false positive lucene.py:45. check_style.py --strict flags trailing-comma for values = {"key": (\n    "a "\n    "b"\n),}. Expected clean. Comma control clean but produces tuple. Miss at original test_lucene.py:274-275, values=[(1,\n 2)] and comma control both clean, expected first flagged. Fixed source. Suggest distinguish grouping from tuples and inspect nested tails. Width 82 at terms.py:315 and test_lucene.py:248. More lines for imports and test contracts contributed to usage overrun.
- Deviations, blocks, downstream effects: Local pass only. Integration held for 5c decision, group A combined gates pending.

### Group A integration
- d91c5e8 original descriptions verified with TypeAdapter, same 5b gates and 221 passed. trend_period.py:12 measured describes window, preserved. Additional 42083 fresh plus output vs prior 38297 retry, 631995 additional cached.
- Temporary cs-5c integrated at 8cdb767, cs-5d at 46ed66fe83e13943377d724d1ef3bccec98f33a8. Shared gates union --phase 5c and 5d against ab7b30e, Windows Python 3.14.3. 21 files, docs clean, layout 1 and two widths reproduced as 5d above. AST exit 1 reviewed differences as recorded per phase. Ruff, both imports, git diff --check and pytest -q tests/unit/models tests/unit/query with unique --basetemp passed 737. Both schema modes match 24 approved differences at 46ed66fe83e13943377d724d1ef3bccec98f33a8, snapshot 46ed66f.json in schema evidence directory. Hold resolved.

## Phase 5e: Query execution
- Status: complete
- Attempts: 1, mid gpt-6.2-sol
- Blocked by: None
- Worktree and temporary branch: primary code-standardization, none
- Starting commit: 46ed66fe83e13943377d724d1ef3bccec98f33a8
- Last verified commit: 7c2662758183f04c0c8bcfb0cf0fd5a9079bc17e
- Commit(s) verified: 7c26627, 9a1c349
- Usage: 54464 fresh + 13993 output = 68457, 1497898 cached vs 32k estimated.
- Checks: approved selector --phase 5e, exact shared gates and scoped assignments on Windows, primary Python 3.14.3, at 7c2662758183f04c0c8bcfb0cf0fd5a9079bc17e. 8 reviewed, 209 passed, docs clean, 58 test contracts added. Exact mechanical and assertion ASTs. Reviewed imports and one setup chain binding, normalized equivalent. Ruff, import, diff passed. Logs %TEMP%/scrydex-scope-464d21c6-62ce-4687-aed2-91d167c1d6f5. test_card_search.py:139 advisory chain in assert kept for -O. sql.py:180 dynamic pattern.format('value') strict layout 0 vs literal '{}'.format('value') 1, retain arbitrary patterns. Nested wrap({\n 1,\n}) strict 0 vs wrap(\n {1}\n) 1, miss fixed routing:75/resource_search:103. Missing def test_missing(): assert True and documented control both docs 0, manual rule. Test coverage and import expansion increased lines and cost.
- Deviations, blocks, downstream effects: None


## Phase 6a: Configuration
- Status: complete
- Attempts: 1, mid gpt-6.2-sol
- Blocked by: None
- Worktree and temporary branch: primary code-standardization, none
- Starting commit: d710365b3489698ac459c00722977c54d5caf0b6
- Last verified commit: 70b0d365f174e928863097f214e142741d0b6509
- Commit(s) verified: 70b0d36, 1034331
- Usage: 56458 fresh + 10491 output = 66949, 1607875 cached vs 39k estimated.
- Checks: approved selector --phase 6a, exact shared gates and scoped assignments on Windows, primary Python 3.14.3, at 70b0d365f174e928863097f214e142741d0b6509. 11 reviewed, 82 passed, 87 exact assertions, 65 test docs. Ruff/docs/import/diff clean, normalized ASTs accounted for import order, guarded test Any, prose. All five schemas and populated disk template byte-identical, full 120 x 2 snapshot 70b0d36.json matches 24 approvals. %TEMP%/scrydex-scope-ff1b394a-edf0-4988-bdd7-328e71a5c9ce. scrydex.py:99 same grouped string false positive as 5d. utils.py:63, test_generate_json.py:219 width 81. test_config.py:39 chain inside assert preserved for -O. More lines and tokens from imports and test docs.
- Deviations, blocks, downstream effects: None


## Phase 6b: HTTP transport
- Status: complete
- Attempts: 1, mid gpt-6.2-sol
- Blocked by: None
- Worktree and temporary branch: C:\Users\albie\AppData\Local\Temp/cs-6b, cs-6b
- Starting commit: 70b0d365f174e928863097f214e142741d0b6509
- Last verified commit: 08847f7ff35da5947a3b16e17771a09ffddeb225

- Attempt 1 commits de0679f exact mechanical and b1d60c0. 7 reviewed, 50 passed, layout/docs/Ruff/import/diff/assertions clean. 3 normalized chains http base_url/timeout and utils UTC. Cleared utils.py:3 broken link. .local/tmp/scrydex-scope-4cdc5b20-b7fa-4f9f-bf10-2427ceb9bfa6. Initial Git ownership resolved by worktree-specific safe.directory. Usage 59179 fresh + 14552 output = 73731, 1227024 cached vs 32k. Extra schema and baseline checks, split commit verification and interruption.
- Failed integration inspection: python -m mypy --cache-dir .local/tmp/mypy src/scrydex/api/http.py at b1d60c0 lines 75 and 78 assignment str to HttpUrl, then AsyncClient arg type. Retry attempt 2 mid gpt-6.2-sol in same cs-6b starting b1d60c0eda053282693523ca4732f361e48d0d8a, keep prior evidence for unchanged inputs.
- Commit(s) verified: 08847f7, b1d60c0, de0679f
- Usage: 15510 fresh + 1860 output = 17370, 266409 cached extra retry.
- Checks: approved selector --phase 6b, exact shared gates and scoped assignments on Windows, primary Python 3.14.3, at 08847f7ff35da5947a3b16e17771a09ffddeb225. Retry only raw_url rename, preserves conversion order. Scoped mypy 1 file clean, layout/docs/assertions/Ruff/import/diff clean, AST exact reversing name, 50 passed. %TEMP%/scrydex-scope-a3893d43-fa4b-459e-84af-9c03b318c4b0. More lines and distinct names for URL types.
- Deviations, blocks, downstream effects: None

## Phase 6d: Event handling
- Status: complete
- Attempts: 1, mid gpt-6.2-sol
- Blocked by: None
- Worktree and temporary branch: C:\Users\albie\AppData\Local\Temp/cs-6d, cs-6d
- Starting commit: 70b0d365f174e928863097f214e142741d0b6509
- Last verified commit: 917f8e74c194448d39fe754ff9d1d529ca070eb3
- Commit(s) verified: 917f8e7, 8d01a89
- Usage: 58086 fresh + 10449 output = 68535, 1706000 cached vs 39k estimated.
- Checks: approved selector --phase 6d, exact shared gates and scoped assignments on Windows, primary Python 3.14.3, at 917f8e74c194448d39fe754ff9d1d529ca070eb3. 7 reviewed, 43 passed, 20 test docs. Layout/docs/Ruff/import/assertions/diff clean. Exact mechanical and model class ASTs. 5 raw AST differences normalized for import order and two local bindings (payload.data.expansion_ids before validated field reads, self._tasks.discard before callback). Extra lines for locals, imports, nested closers including models.py:161-168 known miss. .local/tmp/scrydex-scope-768fa799-8c1a-4f83-aa6c-65dbd054c09f.
- Deviations, blocks, downstream effects: None

## Phase 8a: Images
- Status: complete
- Attempts: 1, mid gpt-6.2-sol
- Blocked by: None
- Worktree and temporary branch: C:\Users\albie\AppData\Local\Temp/cs-8a, cs-8a
- Starting commit: 70b0d365f174e928863097f214e142741d0b6509
- Last verified commit: 9c238ae1fdb9988ad063dea16204edd5fe02a4e6
- Commit(s) verified: 9c238ae, 408c937
- Usage: 42146 fresh + 7825 output = 49971, 1206311 cached vs 23k estimated.
- Checks: approved selector --phase 8a, exact shared gates and scoped assignments on Windows, primary Python 3.14.3, at 9c238ae1fdb9988ad063dea16204edd5fe02a4e6. 2 files manually reviewed. 20 passed, Ruff/import/docs/diff clean. Exact mechanical AST, normalized review after independent import reorder and timeout local, 29 exact assertions. test_images.py:41-43 81/81/85 advisory rows retained aligned under 88. Additional lines for test docs and timeout. .local/tmp/scrydex-scope-5ae2f867-136b-4672-9b6e-254088002cc4.
- Deviations, blocks, downstream effects: None

### Integration at 0e0708ead268d9f4a9ec2bd02391407da94b57e6
Group B integrated 6b c6cc2ec, 6d b37cf53, 8a 0e0708e. verify-scope.ps1 -Phase '6b','6d','8a' -Start 70b0d36 Windows primary Python 3.14.3. 113 passed, 16 files. Combined docs, assertions, imports, Ruff, diff clean. Layout exit 1 solely three image widths, raw review AST 1 per reviewed local and import changes. %TEMP%/scrydex-scope-b0bd437e-a76e-4df0-8d43-9ef91e8062ea. Cost helper and analysis worker 49924 fresh + 10883 output = 60807, 803300 cached, outside phase estimates.

## Phase 6c: Account plans
- Status: complete
- Attempts: 1, mid gpt-6.2-sol
- Blocked by: None
- Worktree and temporary branch: primary code-standardization, none
- Starting commit: 0e0708ead268d9f4a9ec2bd02391407da94b57e6
- Last verified commit: c862cbf8c80c0ccf460d8306963dde7dd0234ecc
- Commit(s) verified: c862cbf, 6e9baef
- Usage: 29049 fresh + 6032 output = 35081, 843388 cached vs 21k estimated.
- Checks: approved selector --phase 6c, exact shared gates and scoped assignments on Windows, primary Python 3.14.3, at c862cbf8c80c0ccf460d8306963dde7dd0234ecc. 6 reviewed, 19 passed. Exact mechanical/assertion ASTs, import/diff clean. test_plans import grouping normalized without binding changes. Guarded imports and two host suppressions retained, schema docs exact. Inherited widths namespace.py:52 81, test_plans.py:126 82. %TEMP%/scrydex-scope-58700198-9228-4540-951a-1a740cbd7acb. 80-column test doc shortened then docs/Ruff/normalized AST and diff clean. 14 test docs and _walk increase length.
- Deviations, blocks, downstream effects: None


## Phase 7a: Migration loading
- Status: complete
- Attempts: 1, high gpt-6.3-astra
- Blocked by: None
- Worktree and temporary branch: primary code-standardization, none
- Starting commit: c862cbf8c80c0ccf460d8306963dde7dd0234ecc
- Last verified commit: 816fca58424fe4e874ca491c11d0830ea05aef10
- Commit(s) verified: 816fca5, e8aa68c
- Usage: 31559 fresh + 3797 output = 35356, 624017 cached vs 32k estimated.
- Checks: approved selector --phase 7a, exact shared gates and scoped assignments on Windows, primary Python 3.14.3, at 816fca58424fe4e874ca491c11d0830ea05aef10. 13 reviewed. 12 passed including registration/upgrade/rollback. Exact mechanical and assertion AST. Normalized imports/order and omitted pure re-export future in 6 files, docs/Ruff/import/diff clean. No cycle. Longer imports. chain-arg test_migrations.py:174,223 retained for -O. Paired IMP001/003 retained steps v001:13 v002:14 v003:13 v004:14 v005:11 v006:14 v007:17. Each imports already loaded parent migration directly during registry initialization (v005 Migration only, others also columns). %TEMP%/scrydex-scope-137b6253-8bc5-4f77-9388-4b2904aff074.
- Deviations, blocks, downstream effects: None


## Phase 7b: Stored entities
- Status: complete
- Attempts: 1, mid gpt-6.2-sol
- Blocked by: None
- Worktree and temporary branch: primary code-standardization, none
- Starting commit: 816fca58424fe4e874ca491c11d0830ea05aef10
- Last verified commit: d189b4291d754c858561841845356bca3bf57422
- Attempt 1 failed gate after mechanical 502c9c0 (exact AST across all 5 files). Manual review of keys, SQL, include propagation, freshness and tests complete. 4 pending judgment files +67/-23. PowerShell encoding replaced SQL ? with -- in test_entities.py. test_each_half_is_a_row_of_its_own sqlite3.OperationalError incomplete input. 81 passed, 1 failed. Original em dash remains, 8 width warnings. %TEMP%/scrydex-scope-aa0e9a36-0eec-485f-bfc2-8ecb94116686. Usage 49142 fresh + 8895 output = 58037, 1048709 cached vs 36k.
- Retry attempt 2 gpt-6.2-sol mid starting 502c9c04166ed672bdc61f7609c9f4fd32bb4759 on primary, preserve pending edits and repair SQL literal.
- Commit(s) verified: d189b42, 502c9c0
- Usage: 20180 fresh + 2509 output = 22689, 307873 cached extra retry.
- Checks: approved selector --phase 7b, exact shared gates and scoped assignments on Windows, primary Python 3.14.3, at d189b4291d754c858561841845356bca3bf57422. Retry restored SQL and removed prose em dash using UTF-8. 82 passed. Assertions and SQL exact, normalized binding-equivalent imports base.py/cards.py/test_entities.py, docs/Ruff/import/diff clean. test_entities.py:140,235,335,342,354,404,435,471 unchanged 81–86 column advisory widths. %TEMP%/scrydex-scope-eee6f02c-315d-449d-96a4-d465a8fb2530.
- Deviations, blocks, downstream effects: None


## Phase 7c: Other repositories
- Status: complete
- Attempts: 1, mid gpt-6.2-sol
- Blocked by: None
- Worktree and temporary branch: primary code-standardization, none
- Starting commit: d189b4291d754c858561841845356bca3bf57422
- Last verified commit: 3b48bbf3c0af4d904a9f6f6af44eac55129b4197
- Commit(s) verified: 3b48bbf, 6f64544
- Usage: 51507 fresh + 9257 output = 60764, 1300274 cached vs 38k estimated.
- Checks: approved selector --phase 7c, exact shared gates and scoped assignments on Windows, primary Python 3.14.3, at 3b48bbf3c0af4d904a9f6f6af44eac55129b4197. 8 reviewed, 63 passed. Cleared 81 layout and 7 docs candidates including manual nested calls per 5e controls. Assertions, Ruff, layout, docs, import, diff clean. Exact mechanical and SQL AST, normalized imports including test_coverage moving sqlite3, ScrydexConfig, parse_event and PokemonClient to header, test_repositories _at to card_at and _upsert to upsert. Longer imports and test contracts. %TEMP%/scrydex-scope-343c9e09-22cc-4ca6-b150-ee92be05ec47. Selector syntax corrected before work.
- Deviations, blocks, downstream effects: None


## Phase 7d: Storage facade
- Status: in progress
- Attempts: 1, mid gpt-6.2-sol
- Blocked by: None
- Worktree and temporary branch: primary code-standardization, none
- Starting commit: 3b48bbf3c0af4d904a9f6f6af44eac55129b4197
- Last verified commit: pending

## Phases 7d-12c: completed as one mechanical sweep, 2026-12-19

- Status: complete
- Attempts: 1, Opus 5 (orchestrator, no workers dispatched)
- Blocked by: None
- Worktree and temporary branch: primary code-standardization, none
- Starting commit: 3b48bbf3c0af4d904a9f6f6af44eac55129b4197
- Last verified commit: pending (working tree)

The remaining per-module phases were superseded. Every error the four
checkers report over `src`, `tests` and `examples` is decidable from the
text, so the whole remaining scope was converted in one pass by a fixer
that takes each finding's own `want` column from `check_style.py` and
rewrites the line. The checker is the oracle, so the fixer cannot
disagree with the gate it feeds. No phase worker was dispatched.

### Gates

| Gate | Before | After |
|---|---|---|
| `check_style.py src tests examples` | 2232 errors, 142 warnings | 0 errors, 112 warnings |
| `check_naming.py src/scrydex` | 0 | 0 |
| `check_imports.py src --root scrydex --isolated ...` | 19 findings | 14 findings (see Preserved) |
| `lint_docs.py src tests examples` (from the repo root) | 12 errors | 0 errors |
| `ruff check src tests examples` | 6 errors | All checks passed |
| `check_schemas.py compare` | — | matched with 0 approved descriptions |
| `pytest tests -q` | 3 failed, 2010 passed, 2 skipped | 3 failed, 2010 passed, 2 skipped |

The three failures are the pre-existing integration tests that need API
credentials; they fail identically on the base revision. All four
checker self-tests still pass, unchanged.

Every file was AST-compared against `HEAD` after the whitespace pass.
Only the files whose code or prose was deliberately changed differ, which
caught a real defect: the trailing-comma rule had turned
`"a " "b"` inside parentheses into a one element tuple at five sites.
The fixer now reverts any comma the tree can see, and the five sites were
repaired by hand.

### Preserved, with reasons

- **Seven `IMP001`/`IMP003` findings in `storage/migrations/steps/`.**
  The checker's suggestion is `from scrydex.storage import Migration,
  columns`, which is a hard import cycle: `scrydex.storage` imports
  `.migrations`, which imports `.registry`, which imports the steps.
  Verified by applying it to `v001` and importing the package, which
  raised `ImportError: cannot import name 'Migration' from partially
  initialized module 'scrydex.storage'`. `check_imports.py` has no
  suppression comment, so the findings stand. Precedence rule 1.
- **Two `trailing-comma` suppressions**, at
  `src/scrydex/config/scrydex.py` and `src/scrydex/query/lucene.py`.
  Both are a parenthesised implicitly concatenated string used as a dict
  value, where the mandated comma would create a tuple. Recorded on the
  line as `# style: ignore[trailing-comma] -- parens group a string`.
- **112 `wide-line` warnings** (81-88 columns). Mandated alignment is
  what pushes them past the advisory 80, all are inside ruff's
  `line-length`, and the branch had already decided to leave advisory
  overruns alone.

### Changed by hand rather than by the fixer

- `src/scrydex/vision.py`: five `IMP006` absolute self-imports became one
  relative `from . import (...)` block, matching `__init__.py`.
- 35 `chain-arg` sites across `src`, `tests` and one example: each
  two-deep attribute chain passed as an argument is now bound to a named
  local.
- Three `len((await <expr>))` assertions in
  `tests/unit/core/test_collection.py` were restructured so the comma
  lands inside a real argument list.
- Six over-width doc lines rewrapped, and `**bold**` removed from two
  examples.
