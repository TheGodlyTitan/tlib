# Task: Implement the Domain Namespace rename, orchestrated through subagents

Two files to read before dispatching anything:

- `.local/branches/domain-namespace/notes.md` is the spec. It is final:
  every name, file, line reference, and the implementation order come from
  there. Read it once, in full.
- `.local/branches/domain-namespace/review.md` is the pre-change inventory:
  every `domain` hit with its file, line, and category. Read its hit list
  once. It predates the decisions, so where it disagrees with the notes,
  the notes win. Ignore its questions section; the notes' Decisions answer
  those.

## Your role: orchestrator

You plan, dispatch subagents, run gates, and apply small fix-ups. You do not
do the bulk editing yourself. This keeps your context small across a long
task. The work is mechanical, but it touches many files, and that is where
context rot causes missed edits.

- Each subagent gets a **self-contained prompt** (template below). Subagents
  don't see this conversation; give them the notes path, their slice, the
  rename contract, and their checklist.
- **Checklists come from `review.md`.** For each dispatch, filter the hits
  marked "means a game" down to the files that subagent owns, and paste
  only those into its prompt.
- Run subagents **in parallel within a wave** and **sequentially across
  waves**. Never start a wave until the previous gate is green.
- Ask for **short reports** (format below), and don't re-read the files a
  subagent changed unless its gate fails.

## Ground rules (for you and every subagent)

- **Rename only.** No behavior changes, no new features, no refactors beyond
  the notes.
- **Keep these unchanged:**
  - `TCG.package` and its values
  - the package directories
  - the `ProductNamespace`-before-`CardNamespace` base order
  - everything in the notes' "Names that stay": the Riftbound `Domain`,
    `Keyword.DOMAIN`, and actual hosts
- **No compatibility aliases** for old names.
- **Open Questions stay open.** Don't retype the error fields (they stay
  `str`), don't fix `integrity/checks/cards.py:40`'s `Finding` call, and
  don't change the `client.pokemon` vs `PokemonClient` asymmetry.
- **Fold test edits into each step,** as the notes suggest, so the suite is
  green at every gate. Wave 5 is prose only.
- **Don't run `tests/integration`.** It costs credits.
- **Strict file ownership.** A subagent edits only the files in its slice.
  If it finds a needed edit outside its slice, it **reports** it instead of
  making it, and you apply it at the gate.

## Baseline (before wave 1)

Run these and record the results:

- `pytest tests/unit`
- `ruff check src tests`
- `mypy src`

Known pre-existing issues: 7 `F401`s in ruff, and 1 mypy error in
`storage/migrations/runner.py`. A gate passes when it shows **no new**
failures compared to this baseline.

## The gate (after every wave)

1. Apply the out-of-slice edits the subagents reported. If there are more
   than a handful, dispatch one fix-up subagent with the list instead.
2. Run:
   - `python -c "import scrydex"`
   - `pytest tests/unit`
   - `ruff check src tests`
   - `mypy src`
3. **If it's red:** dispatch one fix-up subagent with the failure output and
   the wave's reports. Re-run the gate. Don't continue past a red gate.
   After two failed fix-up attempts, stop and report to me.
4. **If it's green:** commit on the current branch with a message naming the
   wave and the notes step(s) it covers.

## Waves

### Wave 1: Free the word, and rename the enum (notes steps 0 and 1)

One subagent.

- **Owns:**
  - `docs/resources.md:9` (only that line)
  - `src/scrydex/lib/domains.py` -> `tcgs.py`
  - `lib/__init__.py`
  - the root `__init__.py` export of `Domain`
  - every `from scrydex.lib import Domain` site listed in step 1
  - the tests that import `Domain`

### Wave 2: Base classes and game namespaces (notes steps 2 and 3)

Seven subagents **in parallel**. Steps 2 and 3 must land together, so the
tree may not import until all seven are done. That's expected: the gate runs
after the whole wave.

- **2-core owns:**
  - `core/domain.py` -> `core/namespace.py` (`BaseNamespace`,
    `CardNamespace`, `ProductNamespace`)
  - `DomainClient` -> `TCGClient` in `core/client.py` (the class rename
    only; nothing from step 4)
  - `core/__init__.py`
  - the `TYPE_CHECKING` import in `core/resource.py:23`
  - `clients/unified.py` and `clients/local.py` (their imports)
  - `tests/support/cases.py` and `tests/support/fakes.py` (imports and
    class names only)
  - the class names in `tests/unit/test_surface.py`
  - `tests/unit/core/test_domain_clients.py` -> `test_tcg_clients.py`

- **2-pokemon, 2-lorcana, 2-mtg, 2-gundam, 2-one_piece, 2-riftbound:** each
  owns its own `src/scrydex/<game>/` package and its `tests/unit/<game>/`.
  - `domain.py` -> `namespace.py`, `<Game>Domain` -> `<Game>Namespace`
  - the `<game>/__init__.py` star import and `__all__`
  - the `TYPE_CHECKING` imports in `cards.py`, `expansions.py`,
    `products.py` and `listings.py` where present
  - `<game>/client.py`'s import and its base `TCGClient`
  - the wording in its namespace docstring

  Each game subagent uses the new core names (`CardNamespace`,
  `ProductNamespace`, `TCGClient`) as a fixed contract. 2-core is creating
  them at the same time.

  In this wave, a subagent's checklist includes only class, module, and
  import hits. Hits that belong to step 4 (the `domain` ClassVar and its
  readers) or step 5 stay off this wave's checklists, even when they're in
  owned files.

### Wave 3: The attribute and its readers (notes step 4)

One subagent. This step can't be split, because the string literal at
`core/client.py:122` has to change in the same commit as the attribute.

- **Owns:**
  - `domain: ClassVar[Domain]` -> `tcg: ClassVar[TCG]` on `BaseNamespace`
    and all six games
  - the six readers tabled in the notes, including `core/client.py:122`'s
    `"domain"` string
  - the private plumbing:
    - `BaseResource._domain` -> `_namespace`, and
      `BaseResource.__init__(domain=)`
    - every `self._domain._request(...)` call site
    - `BaseClient._domain_map()`
    - `TCGClient._namespace_base` and its six assignments
  - `tests/support/cases.py:144`
  - the event and game-client tests the notes name for verification

### Wave 4: Knock-on renames (notes step 5)

Four subagents **in parallel**. Ownership is disjoint; keep it that way.

- **4-events owns:**
  - `events/dispatch.py` and `events/models.py`
  - `core/client.py`: `BaseClient.event(domain=)` and the log at `:419`
    only
  - `examples/14_webhook_events.py`
  - `tests/unit/events/`

- **4-errors owns:**
  - `errors.py`: `NotFoundError.domain` -> `.tcg` and
    `UnsupportedLanguageError.domain` -> `.tcg`, both still `str`
  - `api/utils.py` (`path_parts`)
  - `api/http.py`
  - the `UnsupportedLanguageError` call in `core/namespace.py`
  - the error tests

- **4-storage owns:**
  - `storage/**`, including:
    - the `scrydex_coverage.domain` column
    - `schema/coverage.sql`
    - the new `v007` step and its `registry.py` entry
    - the `Coverage` field, `reindex(domain=)`, `clear(domain=)`, `_table`,
      `_entity_tables`, `stored(domain=)`, `delete_domain`, and the coverage
      repository SQL and unpacking
  - `tests/unit/storage/`, including the `v007` migration test on a
    populated `v006` database, as specified in the notes.
  - Follow the notes' "four things land together" rule.
  - The SQL inside the existing `v001`–`v006` migration steps is history
    and stays. Rename only Python identifiers in those files, such as the
    loop variable over the enum, never a column or table name their SQL
    creates.

- **4-models owns:**
  - `lib/models/domain.py` -> `lib/models/tcg.py` (`TCGModel`,
    `is_tcg_base`)
  - the seven `[D: DomainModel]` generics in `scrydex/models/`
  - `lib/models/shared.py` (the import, the guard, and its message)
  - the `lib/__init__.py` and root `__init__.py` model exports
  - `tests/unit/models/`, including `test_domain_models.py` ->
    `test_tcg_models.py`, `DOMAIN_BASES`, and `test_is_domain_base_*`
  - the model names in `tests/unit/test_surface.py`

  `lib/__init__.py` and the root `__init__.py` were edited in wave 1 and
  only 4-models touches them in this wave.

### Wave 5: Prose (notes step 6, remaining docs and examples)

Three subagents **in parallel**. Docs, docstrings in examples, and comments
only; no code behavior.

- **5-docs-a owns:**
  - `docs/architecture.md`, including the import-rule wording at `:34-35`
    and `:45`
  - `docs/models.md`
  - `docs/resources.md` (the rest of the file)
  - `docs/clients.md`
- **5-docs-b owns:**
  - `docs/cache.md`
  - `docs/testing.md`
  - `docs/api-endpoints.md`
  - `docs/queries.md`
  - `docs/errors.md`
- **5-misc owns:**
  - `README.md` and `tests/README.md`
  - `pyproject.toml:123`
  - `.github/ISSUE_TEMPLATE/feature_request.md`
  - `.claude/CLAUDE.md`
  - `examples/`, except `14_webhook_events.py`; includes renaming
    `05_domain_clients.py` -> `05_tcg_clients.py` and `describe_domain`
  - `integrity/checks/`: local variable names only
  - the `{domain}` -> `{tcg}` placeholder in `images.py`

Every prose subagent applies the notes' Terminology rule: "game" in prose,
`TCG` in code, "domain" only for a host. They leave the "Names that stay"
entries alone.

### Wave 6: Independent verification

One subagent that **has not seen any of the work**. Give it only the notes
path, the `review.md` path, and this task:

- Search the repository (`src`, `tests`, `docs`, `examples`, `integrity`,
  `README.md`, `pyproject.toml`, `.github`, `.claude`) for `domain`,
  `Domain`, and `DOMAIN`, case by case. Do this search **before** opening
  `review.md`, so the result is independent.
- Sort every remaining hit into one of these:
  - allowed: a host, the Riftbound `Domain`, `Keyword.DOMAIN`, or another
    "Names that stay" entry
  - historical: SQL inside an old migration step that must keep it
  - missed: anything else
- Then compare your search with `review.md`:
  - every "means a game" hit in `review.md` must now be renamed
  - every remaining hit in your search must appear in `review.md` as "means
    a host" or "something else"
  - any hit in neither list is unclassified; report it separately
- Check every rename table in the notes against the code. For each row:
  done or not done, with evidence.
- Confirm that the `ProductNamespace`/`CardNamespace` base order is
  unchanged on Pokémon and One Piece, and that `TCG.package` values are
  unchanged.
- Run the gate commands and report the results against the baseline.

If it finds missed or unclassified hits, dispatch one fix-up subagent,
re-run the gate, and commit.

## Subagent prompt template

Fill this in for every dispatch:

```markdown
You are implementing one slice of a rename. Spec:
`.local/branches/domain-namespace/notes.md`. Read the sections relevant to
your slice, plus "Terminology" and "Names that stay".

Slice: <wave / name>, notes step(s) <n>.

You own exactly these files: <list>. Edit nothing else. If you find a
needed edit outside them, list it in your report with its file, line, and
the exact change.

Checklist: these are the pre-change `domain` hits in your files, from
review.md. Line numbers are approximate, because earlier waves may have
shifted them, so match on the symbol or text.
<pasted hits>
Every hit on this checklist must be renamed. Report any that you
deliberately left, and why. Rename hits that aren't on the checklist only
when your slice clearly covers them, and list those in your report.

Rename contract (fixed; other agents rely on it):
Domain -> TCG; BaseDomain/CardDomain/ProductDomain ->
BaseNamespace/CardNamespace/ProductNamespace; DomainClient -> TCGClient;
<Game>Domain -> <Game>Namespace; domain.py -> namespace.py;
lib/domains.py -> lib/tcgs.py; DomainModel -> TCGModel;
is_domain_base -> is_tcg_base; ClassVar `domain` -> `tcg`;
`.package` unchanged.

Rules: rename only, no behavior changes, no aliases; keep the base-class
order; leave Open Questions open; don't run tests/integration.

When done, run the tests for your area: <command>.

Report in at most 15 lines:
- files changed (paths only)
- test result
- checklist hits left unrenamed, and why
- hits renamed that weren't on the checklist
- out-of-slice edits needed (file:line + change)
- anything in the notes that didn't match the code
```

## Final steps

When wave 6 is green:

1. Mark `review.md` as superseded: add a line at the top saying the rename
   is complete and `notes.md` is the record. Don't delete it. Commit.
2. Report to me:
   - one line per wave, with its commit hash
   - the gate results compared to the baseline
   - the verifier's remaining `domain` hits and their categories, including
     any unclassified ones
   - any deviation from the notes, and why
   - the Open Questions, unchanged, so I can decide them next