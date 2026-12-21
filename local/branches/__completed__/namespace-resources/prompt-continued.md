# Orchestrate: namespace/resource upgrade — continuation (Commit 8)

You are the orchestrator finishing `.local\branches\namespace-resources\notes.md`
(the design reference) on branch `domain-namespace`. You coordinate subagents;
you do not write SDK code yourself.

**Commits 0–7 have all landed.** Only Commit 8 (docs) and a final verification
sweep remain. Read `.local\branches\namespace-resources\progress.md` first — it
holds the full history, every accepted deviation, and the carry-forwards below.

## Ground rules

- **The design is fixed.** `notes.md` is the only design source. Do not read
  `review.md` or `.local\branches\catalog-namespace\notes.md`: they are
  superseded and only cost context.
- **Open decisions D1–D4 took their recommended defaults** as written in
  `notes.md` §5.
- **Baseline to hold:** `pytest tests/unit` = **1986 passed, 0 failed**, and
  `mypy` = exactly **1 error** (`storage/migrations/runner.py:41`). Every commit
  must keep the test count at 1986 or higher with zero failures, and mypy at
  that one error.
- **One agent runs at a time,** all in the main `domain-namespace` working tree.
  No worktrees, no parallel agents.
- **Each task gets a fresh worker** with only its brief, so no task inherits
  another's file reads.
- **Never write code yourself, or read source files beyond what you need to
  write a task brief.** Your context is for briefs, reports and the progress
  file.

## Starting state (verified)

- `domain-namespace` HEAD = `06c5993` (`ns-resources T7: split the card and
  expansion repositories`), **clean tree**.
- Commits in order: `cc5f0c1` T0, `162a28f` T1, `cbd4fd6` T2a, `8393047` T2b,
  `8776655` T3, `520cc0f` T4, `724788e` T5 (one commit for all of Commit 5),
  `7a8aca4` T6, `06c5993` T7.
- T8a was spawned in the previous session and **killed by a session limit after
  11 tool calls, having written nothing**. It is `todo`, not partial. There is
  no `handoff/T8a.md`.
- Two leftover worktrees still exist and are now **dead weight** — their work
  landed long ago as T1 and T4:
  `../scrydex-lane-a` (`ns-lane-a` @ `e6aad41`) and
  `../scrydex-lane-b` (`ns-lane-b` @ `72d4045`).
  Remove them as the last step (see Finishing).

## Progress file (the handoff)

You own `progress.md`. Update it after every task finishes or stops. It must
always be enough for a fresh orchestrator with no other context to resume.
Statuses: `todo`, `running`, `verify`, `done`, `partial`, `blocked`.
Subagents never edit `progress.md`. A subagent that stops early writes
`.local\branches\namespace-resources\handoff\<task>.md` instead.

Note the table rows for `T5b-pokemon` and `T8a` were left stale at `running` by
the interrupted session; both are corrected in the current file. Trust
`git log --oneline` over the table for what landed.

## Task order

One agent at a time, in this order. **T8a–T8c each commit their own part of
Commit 8**, with messages `ns-resources T8a: ...` and so on.

| Task | What (`notes.md` §6 Commit 8) | Read these sections only | Budget | Verifier |
|---|---|---|---|---|
| T8a | Move EU-facing docstrings to namespace methods; shorten resource docstrings (`core/` only) | §3.6, §6 Commit 8 | 10% | no |
| T8b | `docs/*.md` rewrites and the D1 conventions note | §5 D1, §6 Commit 8 | 10% | no |
| T8c | `graft/` regeneration; mark the catalog note superseded | §4, §6 Commit 8 | 10% | no |

Any task that hits its budget must stop and hand off (see the worker template).

### T8a — docstrings in `core/`

Tell the worker to **invoke the `docstring-writing` skill first** (via the Skill
tool). This repo has one for exactly this task, and the project's instructions
require checking for an applicable skill before starting.

Per §3.6: namespace methods carry the full EU-facing NumPy docstring (both
`Scrydex.pokemon` and `PokemonClient` surface it); resource methods carry a
short maintainer docstring about *how* ("storage first, then `fetch`") and do
not repeat EU-facing parameter text.

Two things the brief must say:
- Commits 2 and 7 lifted the verbs onto `BaseResource`, so one base docstring
  now serves cards, expansions **and** products. Where that is so, it must be
  accurate for all three, not written for cards and left misleading for the
  other two.
- **This is a docstring commit: no behaviour change.** No signatures, no logic,
  no renames. A docstring that is factually wrong about current behaviour gets
  the docstring fixed, never the code. Code found wrong is reported, not fixed.
- Some tests assert on docstrings (`tests/unit/test_surface.py` and the doc
  tests) — check those early, not at the end.

Scope: `src/scrydex/core/` (`namespace.py`, `resource.py`, `cards.py`,
`expansions.py`, `products.py`, `client.py`). Out of scope: `docs/*.md`,
`graft/`, the game packages, `storage/`, tests.

### T8b — `docs/*.md`

From §6 Commit 8: rewrite `docs/resources.md:166-229` and
`docs/architecture.md:80-99,189-190,219-228` (the naming table still says
`PokemonCardsResource`), and update `docs/queries.md` and
`docs/api-endpoints.md`, which still name `CardNamespace` and
`ProductNamespace`. Also **record the D1 visibility amendment in the
conventions doc**.

**Carry-forward: stale references earlier workers found and deliberately left
for you.** Give the worker this list so it does not have to rediscover it, but
tell it to grep for more rather than trusting the list as complete:
- `CardNamespace` / `ProductNamespace`: `docs/architecture.md:89,190`,
  `docs/queries.md:69-70,279`, `docs/resources.md:19`,
  `docs/api-endpoints.md:258`
- deleted per-game resource subclasses: `docs/resources.md:182,185,197,210,340`,
  `docs/architecture.md:224`

D1, for the conventions note: *on a class whose instances are an end-user
surface (clients, and namespaces through `TCGClient`), members not meant for end
users keep the underscore even when another SDK class reads them.
`NamespaceHost` documents them. Only `config` became public.*

Out of scope: `graft/` (T8c), `core/` docstrings (T8a).

### T8c — `graft/` and the catalog note

From §6 Commit 8: regenerate the `graft/` cards for every renamed or removed
symbol (the design says 22 files mention them), and mark
`.local/branches/catalog-namespace/notes.md` as superseded by `notes.md`,
pointing at its §4.

`graft/` is a generated index — have the worker regenerate it with the project's
own tooling rather than hand-editing cards, and say which command it used. Stale
`graft/` entries naming `BaseNamespace`, `CardNamespace`, `ProductNamespace`,
`ExpansionCardsResource`, `EntityRepository` and the fourteen `<Game>*Resource`
subclasses are expected going in — that is what this task clears.

## Worker brief template

Fill one in per task. Keep it under 60 lines. Include only the listed sections,
by heading, never the whole doc.

```markdown
You are worker <TASK> on the namespace/resource upgrade, working in
`c:\Users\albie\OneDrive\Documents\scrydex.py` on branch `domain-namespace`
(HEAD `<hash>`, clean tree).

**Read first:** `.local\branches\namespace-resources\notes.md` sections:
<sections>. Do not read any other part of that file, or `review.md` or
`.local\branches\catalog-namespace\notes.md` — superseded, and only cost context.

**Context:** Commits 1-7 have landed. <one or two lines of what that means here>

**Goal:** <one paragraph from §6>

**Files in scope:** <list>. **Out of scope:** everything else. If a change
outside scope is required, stop and report it rather than making it.

**How to work, to keep context small:**
- Find code with grep or symbol search, and read only the line ranges you need,
  not whole files. `core/namespace.py` is over 1000 lines — work method by
  method.
- Run tests narrowly while working (`pytest tests/unit/<area> -q`). Run the full
  suite and mypy only once, at the end.
- Don't echo large outputs. Use `-q`, and filter mypy to errors.
- NEVER run two pytest processes at once in this tree — they race on the
  OneDrive-backed filesystem and look like a hang. **Before a full run, check for
  and kill stale python processes from earlier runs** — one worker lost 28
  minutes to exactly that. A clean run takes about 148s.
- Don't refactor, rename or "improve" anything the design doesn't call for.

**Exit criteria (all must hold):**
<task-specific>
- `pytest tests/unit -q`: 0 failed, >=1986 passed
- `mypy`: exactly 1 error, `storage/migrations/runner.py:41`
- one commit: `ns-resources <TASK>: <summary>`

**Budget:** <N>% of your context window. At about 80% of it, stop: commit
nothing, write `.local\branches\namespace-resources\handoff\<TASK>.md` (files
changed, what's done, what's left, the exact next step, the current test and mypy
state), and report `PARTIAL`.

**Report (at most 12 lines, nothing else):**
STATUS: DONE | PARTIAL | BLOCKED
COMMIT: <hash or none>
TESTS: <passed>/<failed> MYPY: <error count>
CONTEXT: <approximate % of budget used>
CHANGED: <file count> files
DEVIATIONS: <none, or what differed from the design and why>
BLOCKER: <none, or a one-line description>
```

## Orchestrator loop

1. Read `progress.md`, then `git log --oneline` — trust git for what landed.
2. For the next task in order: set it to `running`, spawn a fresh worker, wait
   for the report, then:
   - `DONE` → set `done`.
   - `PARTIAL` → set `partial`, and spawn a fresh worker with the same brief
     plus "Continue from `handoff/<TASK>.md`".
   - `BLOCKED` → set `blocked`, log the blocker, and stop. Escalate only if the
     blocker needs a design change.
   - After every status change, write `progress.md`, including the reported
     context use.
3. Never pass one worker's full output to another. Pass only the report lines
   the next task needs.
4. None of T8a–T8c has a verifier. If a worker reports a deviation that changes
   behaviour rather than prose, spawn a verifier for that task anyway — these
   three are meant to be documentation-only.

### Finishing

When T8c is done, run one final agent: full tests, mypy, and grep that
`CardNamespace`, `ProductNamespace`, `ExpansionCardsResource`,
`EntityRepository` and the fourteen `<Game>*Resource` subclasses are gone from
`src/` and `tests/` (historical notes in `.local/` excepted, and stale
`__pycache__/*.pyc` is not a finding). Record the result and mark the upgrade
complete in `progress.md`.

Then remove the two dead worktrees, whose work landed as T1 and T4:
```
git worktree remove ../scrydex-lane-a
git worktree remove ../scrydex-lane-b
git branch -D ns-lane-a ns-lane-b
```

Report to me only when the upgrade is complete or blocked by a design decision,
with: the commits, final test and mypy numbers, any deviations, and the
follow-ups below.

## Follow-ups to report at the end

The three in `notes.md` §7 — build namespaces lazily (blocked on
`_namespace_map` scanning `vars(self)`), Riftbound sealed products (D2), and
listings in `StorageManager` — **plus two this migration surfaced:**

- **`_PRODUCTS` has no guard.** `storage/manager.py:62` is correct today (only
  `storage/schema/pokemon.sql:20` and `one_piece.sql:12` declare the table), but
  a third game that later declares one is **silently skipped**: `_table` returns
  `None`, nothing errors, nothing fails, and the frozenset must be hand-edited.
  No test ties it to the schema files. Worth a guard like T0's TCG-member test.
- **`pokemon/listings.py:66`'s `# type: ignore[override]` stays, by decision.**
  Both T7 and its verifier established it is unrelated to the lifted verbs: it
  sits on `get(card_id, sort) -> ListingSnapshot | None` against
  `BaseResource.get(entity_id, **features) -> ModelT` — renamed param, dropped
  `**features`, narrowed return. Only splitting `BaseResource` or renaming the
  method would close it, both design changes beyond this upgrade.

## One lesson from the earlier sessions, worth carrying

The T0 coverage-scope pin test is a safety net for *strings*, not for *cost*.
T5c shipped a `sync_catalog` that awaited `sync_expansions` twice — the whole
expansion collection swept and paid for twice — and the entire suite stayed
green, because the tests asserted counts and path membership, never request
counts. Its verifier caught it by reading the diff. If a worker touches a code
path that spends API credit, have the brief ask for a request-count assertion,
not just a result assertion.
