# scrydex-rewrite: handoff

State on 2026-12-26. **All ten stages are built, reviewed and tested, and every finding is fixed.** Every row of the parity checklist is ticked. What is left needs the owner: a commit, and the checks below that need the network or another system.

| File | Holds |
|---|---|
| [plan.md](plan.md) | The approved design, the parity checklist, the choices made since, and the owner's decisions |
| [gaps.md](gaps.md) | GAP-01 to GAP-14, ending with the ranked summary of what Endpoint should add |
| [scrydex-bugs.md](scrydex-bugs.md) | SDK-01 to SDK-46, faults in the current SDK. None is fixed there |
| [review/](review/) | What each late review found and how it was fixed: [stage 5](review/stage-5.md), [stage 6](review/stage-6.md), [stage 9](review/stage-9.md), [stages 7 and 10, and the fixes](review/stage-7-10.md) |

## Not committed

**Nothing since commit `5a10cd0` is committed.** The working tree also holds changes that aren't part of this work: those under `endpoint/`, which another session was still editing on 2026-12-26, and the deletions under `local/agents/`. For this work, commit only:

- `scrydex-rewrite/`
- `local/scrydex-rewrite/`
- the learnings in `.trail/learnings/` dated 2026-12-26

The merge of `errors/` into one `errors.py` was the owner's own change. Keep it.

## What was checked

On Windows, on 2026-12-26:

- 2,426 unit tests pass on Python 3.14 with Endpoint as it was in the working tree, and on 3.12 with Endpoint at commit `5a10cd0`.
- The five parity scenarios pass on 3.14.
- mypy strict and ruff are clean, and `tests/typing/clients.py` holds the types of every client.
- The coding-rule scripts report no errors but three imports. They reach past `scrydex.lib` for `Language` and `LanguageCode`, which are kept out of the root on purpose, since games have their own `Language`.
- Guards were disabled one at a time, 368 in all, in `account`, `api`, `clients`, `config`, `events`, `fetch`, `pokemon`, `query`, `resources`, `storage` and `utils`. `images` had its own run in stage 9. Each that changes a result is noticed by a test.

**Not checked:** the live API, the integration tests, Linux, macOS, and two separate processes on one database. SDK-21 and SDK-22 come from reading the source.

## What could come next

- Try it on the live API, with the owner's agreement, since it spends credits. The open questions are in [plan.md](plan.md), section 6, and how the API reads letter case and reserved words in a search.
- The deferred features are in [plan.md](plan.md), sections 5 and 7: Riftbound sealed products, the page size of 250, and the design notes.

## Rules that still apply

- Don't change `scrydex/` or `endpoint/`. A reproduced Endpoint bug goes into its registry as `unverified`, through the registry's tooling. BUG-0199 is from this work; BUG-0200 isn't.
- Record each gap in `gaps.md` when it's found, and comment its workaround with the gap ID.
- Ask before any live API call. Never write keys or secrets to files, fixtures or logs. Don't push or merge.
- The integration tests, `.env` and `scrydex.db` are off limits in the project settings.
- Python follows `.agents/skills/python-coding`.

## Running the checks

From `scrydex-rewrite/`. The tests need no network.

```bash
.venv/Scripts/python.exe -m pytest tests/unit
.venv/Scripts/python.exe -m pytest tests/parity
.venv/Scripts/python.exe -m mypy src
.venv/Scripts/python.exe -m ruff check src tests examples
```

- The unit suite takes about four minutes in one piece. Run by folder at the same time, it takes about one.
- The parity scenarios need the current SDK in `scrydex/` beside the rewrite.
- `scrydex` isn't installed in `.venv`. pytest finds it by path; for a script, set `PYTHONPATH=src`, and for mypy on `tests/typing`, `MYPYPATH=src`.
- `.venv` uses `endpoint/` as it is in the working tree, so an edit there can break these tests.
- A script that fails without closing its client can hang when it exits, so run it with a time limit.
