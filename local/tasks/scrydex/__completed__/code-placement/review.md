# Code placement review

Reviewed `db30089..a495512` on 2026-12-16. The implementation covers the scheduled moves in phases 0–9. Phase 10 was deliberately skipped. **One accepted decision is missing, and the zero-orphan requirement remains unmet.** The remaining work fits in the existing modules, tests and architecture guide.

## Finish before publication

### 1. Apply the decision to make the image helpers private

Q3 in the upgrade preamble was accepted but never assigned to a phase. In `src/scrydex/images.py`, rename `write_atomic` (line 57) and `prune_folder` (line 81) to `_write_atomic` and `_prune_folder`. Update both writes (255 and 411) and the callable passed to `asyncio.to_thread` (279). No other source or test file references either name.

Keep the single module and its existing `__all__`. Check that a whole-word search for the old names in `src` and `tests` is empty and run `tests/unit/test_images.py`.

### 2. Resolve the conflict between Q2 and the orphan gate

The deleted empty client was the old orphan. Its replacement in the graph is the retained module `scrydex.vision`. The graph measures source imports only. A test importing the module cannot satisfy the hard target of zero. The graph's exit code **1** comes from the four game imports, independently of the orphan count.

Recommend recording an explicit exception in the acceptance criteria and progress log, subject to owner agreement. Require exactly `{scrydex.vision}` as the orphan set while Q2 holds, and zero other orphans. Keep the original target marked unmet until that decision is recorded. Retire the exception when a real consumer exists. Avoid an artificial import, root re-export, deletion of the models or removal of vision from the scan.

Keep F1 open. The only permitted interim edges are from `scrydex.vision` to `lorcana`, `mtg`, `pokemon` and `riftbound`. Check the destinations as well as the count.

### 3. Make the vision surface test independent of execution order

The normal run passes all 42 surface tests. Reversing the two relevant tests gives **1 failure and 8 passes**. Reproduce from the repository root with the project environment active.

```sh
python -m pytest -q tests/unit/test_surface.py::test_vision_is_still_importable_just_not_promised tests/unit/test_surface.py::test_withdrawn_from_the_root
```

At `tests/unit/test_surface.py:160–171`, importing a submodule binds it on its parent. After that, `hasattr(scrydex, "vision")` is true even though wildcard imports still exclude it. This pre-existing assumption makes future vision tests sensitive to collection order.

Check vision's absence from `scrydex.__all__` before and after explicit import. If checking that a plain root import leaves vision unloaded, do that in a fresh interpreter. Retain the existing checks for withdrawn classes. Run both orders without mutating the package or clearing the module cache.

### 4. Correct the published placement guide

Update `docs/architecture.md:112–138` and the related test description in `tests/unit/test_surface.py:15–24`. The guide still sends maintainers to deleted paths and states the opposite of the model test.

| Area | What the guide should say |
| --- | --- |
| `models/` | Owns the hierarchy and concrete shared models. Each concrete shared model derives from `SharedModel` and takes a first type parameter bounded by `TCGModel`. Hierarchy exports are exempt. |
| `lib/` | Shared enums live directly here. Remove `common/` and `models/` from the tree. Mention the two shared enums and their game re-exports. |
| `storage/repositories/` | Owns `includes.py` and `base.py::fresh_filter`. Remove includes from the `utils/` entry. |
| `vision.py` | Contains response models and the four-game union. There is no client or promised root export. Document the temporary dependency exception. |

Point the public-import section at `tests/unit/test_surface.py`. Briefly distinguish the composing `clients/` package from shared code and explain that the dependency rule applies at runtime. This keeps the placement decisions available in a tracked document.

## Focused regression improvements

- **Check resolved imports.** The phase 6 test at `tests/unit/test_surface.py:228–263` covers its ten requested locations, but line prefixes miss `from scrydex import pokemon`, `from .. import pokemon` and deeper relative imports. They also flag imports guarded by `TYPE_CHECKING`, contrary to rule 3a. Use Python's syntax tree to check actual runtime targets. Include fixtures for those cases and a forbidden client import. Report package-relative paths so failures identify the offending file.
- **Cover the rest of the graph in CI.** The local scan also checks `account`, `events` and `images` for game imports. Add those checks and a separate exact check for vision's four targets. Preserve the distinction between game and client restrictions. Keep the checks in the tracked unit suite. The local analysis scripts are absent from a clean checkout.
- **Preserve enum identity.** Add assertions in `tests/unit/test_surface.py` that Pokémon and Lorcana expose the same `LegalityStatus` as `scrydex.lib`, and Pokémon and One Piece expose the same `ProductCondition` as `scrydex.lib`. Check membership in each game facade's `__all__`. Both identity checks passed manually. The current annotation test compares names, so separate classes with the same name could pass. Keep game-specific `LegalityFormat` classes separate and leave the root export list unchanged.

## Verification and handoff

The image and surface suites passed **62 tests** with access to the Windows temp directory. I also ran the reversed-order reproduction, enum identity checks and both local analysis scripts. Duplication exited 0. The graph reported the four vision edges, one vision orphan, zero game-to-game imports, zero cross-package runtime cycles and six game facade cycles. The last full unit result **1,994 passed, 2 skipped** comes from the phase 8 log. Coverage was not verified in this review.

After the changes, repeat the reversed-order check and run the following with the project environment active.

```sh
python -m pytest tests/unit/test_images.py tests/unit/test_surface.py -q
python -m pytest tests/unit -q --cov --cov-report=term-missing --cov-fail-under=97
git diff --check db30089
```

Where the local scripts are available, rerun both with the same inputs. Expect zero identical enum pairs and compare the graph with the exact results above.

```sh
python .local/branches/code-placement/scripts/duplication.py --src src --root scrydex --features pokemon lorcana mtg gundam one_piece riftbound --shared models lib config query utils errors core api storage account events images vision
python .local/branches/code-placement/scripts/import_graph.py --src src --root scrydex --features pokemon lorcana mtg gundam one_piece riftbound --shared models lib config query utils errors core api storage account events images vision
```

**Separate publication risks.** The workflow's Ruff command reported a missing top-level `scripts/` directory and five unused imports in MTG, two repositories and two tests. Mypy reported a possibly absent row at `storage/migrations/runner.py:41`. These are outside the placement changes. The branch diff also reports trailing whitespace from `2699786` at `storage/manager.py:28,43` and `storage/migrations/migration.py:8`. The progress log explicitly leaves those edits alone. Track these separately before claiming clean CI.

Keep `ListingEntity` shared, both `ProductPrice` models separate, Lorcana language unchanged and `ProductCondition.U` intact. Packaging SQL files, changing enum fallback behavior and redesigning `sweep` remain separate work.
