# Domain Namespace rename â€” progress

Plan: `.local/branches/domain-namespace/prompt.md` (the resume brief calls it
`orchestration.md`; that file does not exist, `prompt.md` is the plan).

## Completed waves

| Wave | Notes steps | Commit |
|---|---|---|
| 1 â€” free the word, rename the enum | 0-1 | `a760dd1` |
| 2 â€” base classes and game namespaces | 2-3 | `8644cdb` |
| 3 â€” the attribute and its readers | 4 | `d06267c` |

## Wave in progress

**None. The rename is complete.** All six waves committed, `review.md`
marked superseded. What remains is the owner's: the Open Questions below.

## Gate results

Baseline: 1957 tests passing, 7 `F401` in ruff, 1 mypy error at
`storage/migrations/runner.py:41`.

- Wave 2 gate â€” import OK, 1957 passed, 7 F401, 1 mypy. Green.
- Wave 3 gate â€” import OK, 1957 passed, 7 F401, 1 mypy. Green.

Both re-run by the orchestrator, not taken from a subagent's report.

## Out-of-slice edits reported but not applied

Wave 4's three were passed into wave 5's prompts and all landed:
`README.md:266` and `docs/cache.md:514` (`clear(domain=)` -> `clear(tcg=)`)
and `docs/architecture.md:47` (the renamed surface test).

Still outstanding, and **deliberately not applied** — they are not renames,
so they fall outside this change:

- `docs/architecture.md:48` cites `tests/test_surface.py`; the real path is
  `tests/unit/test_surface.py`.
- `docs/clients.md:154` cites `tests/test_unified_client.py`; the real path
  is `tests/unit/clients/test_unified.py`.
- `docs/cache.md:42` and `docs/config.md:290` say `BaseNamespace` "is where
  forever becomes `math.inf`"; the conversion is in `CardNamespace.__init__`
  (`core/namespace.py:246-249`). The class named does exist, so the prose is
  not broken, just misattributed — and it was misattributed before this
  branch.
- `docs/cache.md:214-233` lists migration steps illustratively and does not
  mention the new `v007` or `SCHEMA_VERSION` 7. Nothing false is stated;
  adding a bullet would be a content change.
- `integrity/checks/cards.py:23` and `expansions.py:20` call
  `client.onepiece`, but the attribute is `one_piece`. A second pre-existing
  reason that file cannot run.
- `graft/` holds stale generated index entries for renamed files. Generated,
  regenerates, not edited.

`src/scrydex.py.egg-info/PKG-INFO` is a build artifact derived from
`README.md`; it regenerates and was not edited.

## Deviations from the notes

1. **Wave 2 reached outside its declared slices.** The previous session's
   wave 2 also edited `api/http.py`, `core/cards.py`, `core/collection.py`,
   `core/expansions.py`, `core/products.py`, `tests/unit/query/*`,
   `tests/unit/storage/test_coverage.py` and
   `tests/integration/test_refresh.py` â€” knock-on class-name and docstring
   edits. Kept; reverting them would break the import.

2. **`BaseClient._domain_map` -> `_namespace_map`.** The notes required the
   rename but never gave the new name. Chosen in wave 3 to match
   `_namespace_base`. Owner may prefer `_tcg_map`.

3. **`review.md` is not a complete inventory.** Its checklist missed
   `tests/unit/lib/` entirely, which reads the ClassVar through
   `case.domain.domain.value`. Wave 3 had to edit
   `tests/unit/lib/test_enums.py:184,191,211` and
   `tests/unit/lib/test_sync.py:35` to keep collection working. Wave 6's
   verifier must not treat `review.md` as exhaustive.

4. **Names the notes never specified.** Each was chosen by the slice that
   needed it and is recorded here so wave 6 can check them rather than
   flag them: `BaseClient._domain_map` -> `_namespace_map`;
   `delete_domain` -> `delete_tcg`; `DOMAIN_BASES` -> `TCG_BASES`;
   `every_domain` -> `every_tcg`;
   `test_the_shared_layer_imports_no_domain_and_no_client` ->
   `..._no_tcg_and_no_client`.

5. **Two stale rows in the notes/review, found by wave 4.** The notes table
   `EventDispatcher.on`; the method is `EventDispatcher.event`. The review
   checklist names `clear_feature(domain=)` in
   `storage/repositories/coverage.py`; the method is `mark_stale`. Neither
   is a code problem — the checklists were stale.

6. **Wave 5 covers five docs the plan's slices omitted.** `review.md` lists
   14 `docs/*.md` with hits; `prompt.md`'s wave 5 assigns only 9.
   `docs/usage.md`, `docs/distribution.md`, `docs/images.md`,
   `docs/config.md` and `docs/http.md` were unassigned, and were given to
   5-docs-b (the lighter slice) so wave 6 does not report them as missed.

7. **`src/scrydex.py.egg-info/PKG-INFO`** still carries `PokemonDomain`. It
   is a build artifact derived from `README.md` (wave 5, 5-misc) and
   regenerates. Not edited.

## Open Questions â€” still open, untouched

The error fields stay `str`; `integrity/checks/cards.py:40`'s `Finding` call
is unfixed; the `client.pokemon` vs `PokemonClient` asymmetry stands.
