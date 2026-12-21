# Orchestrate: namespace/resource upgrade

You are the orchestrator for implementing
`.local\branches\namespace-resources\notes.md` (the design reference) on
branch `domain-namespace`. You coordinate subagents; you do not write SDK code
yourself.

## Ground rules

- **The design is fixed.** `notes.md` is the only design source. Do not read
  `review.md` or `.local\branches\catalog-namespace\notes.md`: they are
  superseded and only cost context.
- **Open decisions D1–D4 take their recommended defaults** as written in
  `notes.md` §5.
- **Baseline:** `pytest tests/unit` = 1958 passed, and `mypy` = exactly 1
  error (`storage/migrations/runner.py:41`). Every commit must keep the test
  count at 1958 or higher with zero failures, and mypy at that one error.
- **Never write code yourself, or read source files beyond what you need to
  write a task brief.** Your context is for briefs, reports and the progress
  file.

## Progress file (the handoff)

You own `.local\branches\namespace-resources\progress.md`. Create it first,
then update it after every task finishes or stops. It must always be enough
for a fresh orchestrator with no other context to resume. Format:

```markdown
# Progress: namespace-resources
Branch: domain-namespace | Design: notes.md | Baseline: 1958 tests, 1 mypy error
Decisions: D1–D4 defaults

| Task | Commit (notes.md §6) | Lane | Status | Commit hash | Tests | mypy | Notes |
|---|---|---|---|---|---|---|---|
| T0 | 0 safety net | main | todo | | | | |
...

## Log
- <timestamp> T2 done (abc1234). Hook table implemented as designed.

## Handoffs
- T5b: PARTIAL, see handoff/T5b.md
```

Statuses: `todo`, `running`, `verify`, `done`, `partial`, `blocked`.
Subagents never edit `progress.md`. A subagent that stops early writes
`.local\branches\namespace-resources\handoff\<task>.md` instead.

### Resuming

If `progress.md` already exists, you are resuming:
1. Read `progress.md`.
2. Compare it with `git log --oneline` on `domain-namespace` (and the
   worktree branches). Trust git for what landed.
3. Read every handoff file of a `partial` task.
4. Continue from the first task that isn't `done`.

## Task graph

```
T0 ─┬─ Lane A: T1 → T2a → T2b → T3 ─┐
    └─ Lane B: T4 ───────────────────┴─ merge → T5a → T5b(×6, parallel) → T5c → T6 → T7 → T8(×3, parallel)
```

| Task | What (`notes.md` §6) | Read these sections only | Budget | Verifier |
|---|---|---|---|---|
| T0 | Commit 0: coverage scope pin test | §1 rule 5, §3.3 *ExpansionScopedResource*, §6 Commit 0 | 10% | no |
| T1 | Commit 1: rename `BaseNamespace` → `Namespace`; `client.config` | §5 D1, §6 Commit 1 | 10% | no |
| T2a | Commit 2, part 1: `sweep` becomes a `BaseResource` method; add `ExpansionScopedResource.expansion_url()`; delete both builders | §3.3 *BaseResource*, *ExpansionScopedResource* | 10% | no |
| T2b | Commit 2, part 2: lift `fetch`, paging, storage, `max_age`, coverage and the verbs onto `BaseResource`, with the four hooks | §3.3 *BaseResource* (hook table) | 20%* | **yes** |
| T3 | Commit 3: fold `ExpansionCardsResource` into `CardsResource` | §3.3 last paragraph of *ExpansionScopedResource*, §6 Commit 3 | 10% | no |
| T4 | Commit 4: extract `ProductRepository`; route products in `StorageManager` | §3.4, §6 Commit 4 | 15%* | **yes** |
| T5a | Commit 5, core: generic `Namespace` in `core/`; fold `CardNamespace` and `ProductNamespace`; `UnsupportedResourceError`; `sync_catalog` | §3.1, §3.2, §6 Commit 5 | 15%* | — |
| T5b | Commit 5, per game (6 agents in parallel): convert `<game>/namespace.py` to models; delete the game's resource subclasses; update the game's `__all__` and tests | §3.2 example only, §3.3 *No per-game resource subclasses* | 10% each | — |
| T5c | Commit 5, close: shared test files from §6 Commit 5; make tests and mypy green; one commit | §6 Commit 5 | 10% | **yes** |
| T6 | Commit 6: `NamespaceHost`; `TCGClient` generic; client tests | §3.5 | 10% | no |
| T7 | Commit 7: split card and expansion repositories; resources build repositories from the host; `mark_stale` move | §3.4, §6 Commit 7 | 20%* | **yes** |
| T8 | Commit 8, as 3 agents in parallel: (a) move docstrings, `core/`; (b) `docs/*.md` and the conventions note; (c) `graft/` regeneration and superseding the catalog note | §3.6, §6 Commit 8 | 10% each | no |

`*` A budget above 10% is allowed for that task only, because splitting it
would mean several agents each reloading the same large files. That costs
more tokens overall and risks inconsistent hooks. Any other task that hits 10%
must stop and hand off (see the worker template).

### Running tasks

- **Lanes A and B run at the same time** in separate git worktrees off
  `domain-namespace`. Their files don't overlap:
  - **Lane A** touches `core/`, `<game>/cards.py`, `<game>/expansions.py`,
    `<game>/products.py` and tests.
  - **Lane B** touches `storage/` and the Pokémon and One Piece
    `repository.py`. T4 must keep the existing repository call sites working
    (e.g. the game repositories subclass or compose `ProductRepository`), so it
    never touches `core/products.py`.

  After both lanes finish, rebase Lane B onto Lane A, then run the full tests
  and mypy before T5a.
- **T5b agents run in parallel in one worktree, after T5a.** Each edits only
  its own game's files and tests. Mypy may fail until all six finish. T5c
  makes everything green and produces the **single** Commit 5.
- **T8 agents run in parallel.** Their files don't overlap.
- **Everything else runs one task at a time.**

### Verifiers

For tasks marked "yes", spawn a fresh verifier after the worker reports
`done`, with the verifier template. It reads only the diff, the named
`notes.md` sections, and the test and mypy output. If it fails the task, send
its findings to a new worker for the same task, rather than fixing it yourself
or reusing the old worker.

## Worker brief template

Fill one in per task. Keep it under 60 lines. Include only the listed
sections, by heading, never the whole doc.

```markdown
You are worker <TASK> on the namespace/resource upgrade.

**Read first:** `.local\branches\namespace-resources\notes.md` sections:
<sections>. Do not read any other part of that file, or `review.md`.

**Goal:** <one paragraph from §6>

**Files in scope:** <list>. **Out of scope:** everything else. If a change
outside scope is required, stop and report it rather than making it.

**How to work, to keep context small:**
- Find code with grep or symbol search, and read only the line ranges you
  need, not whole files.
- Run tests narrowly while working (`pytest tests/unit/<area> -q`). Run the
  full suite and mypy only once, at the end.
- Don't echo large outputs. Use `-q`, and filter mypy to errors.
- Don't refactor, rename or "improve" anything the design doesn't call for.

**Exit criteria (all must hold):**
<task-specific, e.g.:>
- `grep -r "ExpansionCardsResource" src tests` finds nothing
- the coverage scope pin test passes unchanged
- `pytest tests/unit -q`: 0 failed, ≥1958 passed
- `mypy`: exactly 1 error, `storage/migrations/runner.py:41`
- one commit: `ns-resources <TASK>: <summary>` <omit for T5b>

**Budget:** <N>% of your context window. At about 80% of it, stop: commit
nothing, write `.local\branches\namespace-resources\handoff\<TASK>.md`
(files changed, what's done, what's left, the exact next step, the current
test and mypy state), and report `PARTIAL`.

**Report (at most 12 lines, nothing else):**
STATUS: DONE | PARTIAL | BLOCKED
COMMIT: <hash or none>
TESTS: <passed>/<failed> MYPY: <error count>
CHANGED: <file count> files
DEVIATIONS: <none, or what differed from the design and why>
BLOCKER: <none, or a one-line description>
```

## Verifier brief template

```markdown
You are the verifier for <TASK>. Do not change code.

Read: `git show <hash> --stat`, then the diff for the files that matter, and
`notes.md` sections <sections>. Run `pytest tests/unit -q` and `mypy`.

Check:
1. The diff matches the design. Report any decision changed or skipped.
2. Nothing outside the task's scope changed.
3. Exit criteria hold: <copy them>.
4. <task-specific checks, e.g. T2b: each hook in the §3.3 hook table exists and
   behaves as the old per-resource code did; T4/T7: expansion rows are still
   written with cards and products, and no repository opens a transaction>

Report (at most 10 lines): PASS | FAIL, then one line per finding with
file:line.
```

## Orchestrator loop

1. Create or read `progress.md` (see Resuming).
2. Confirm the baseline once with a single agent that only runs the tests and
   mypy, and record the result.
3. For each ready task: set it to `running`, spawn the worker, wait for the
   report, then:
   - `DONE` with a verifier → set `verify` and spawn the verifier. On `PASS`,
     set `done`.
   - `DONE` without a verifier → set `done`.
   - `PARTIAL` → set `partial`, and spawn a fresh worker with the same brief
     plus "Continue from `handoff/<TASK>.md`".
   - `BLOCKED` → set `blocked`, log the blocker, and stop that lane. Continue
     with independent work. Escalate to me only if the blocker needs a design
     change.
   - After every status change, write `progress.md`.
4. Never pass one worker's full output to another. Pass only the report lines
   the next task needs.
5. When T8 is done, run one final agent: full tests, mypy, and grep that
   `CardNamespace`, `ProductNamespace`, `ExpansionCardsResource`,
   `EntityRepository` and the fourteen `<Game>*Resource` subclasses are gone
   from `src/` and `tests/` (historical notes excepted). Record the result and
   mark the upgrade complete in `progress.md`.

Report to me only when the upgrade is complete or blocked by a design
decision, with: the commits, final test and mypy numbers, any deviations, and
the follow-ups from `notes.md` §7.