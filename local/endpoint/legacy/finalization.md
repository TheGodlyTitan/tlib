# Endpoint finalization

What is left before Endpoint is finished, for the owner to review. Collected on
2026-12-21 from the documents removed from `endpoint/examples/`, the completed
proposals and the last committed progress notes. Items those documents listed as
open but the code has since fixed are left out.

"Reproduced" means a script showed the behaviour that day. "Read" means it was seen
in the code only.

`endpoint/development/remaining.md` was deleted without ever being committed, and two
retrospectives linked to it. If it held anything not listed here, only you can add it.

## Release blockers

- **A Scrydex API key is public.** It is in `local/scripts/testings/script.py` in
  commit `d7b3943`, on `origin/main` of a public repository. A copy is in
  `local/archive/scrydex/scripts/testings/script.py`, which Git does not ignore.
  Revoke the key first. Removing it from the files or history does not undo it.
- **CI has not run.** Linux, macOS and Python 3.13 are untested until a push.
- **The PyPI name and the version policy** are not settled.

The five decisions listed here before (A to E) were made and implemented on
2026-12-22. `endpoint/CHANGELOG.md` records each.

## Decide or fix before 0.1.0

### 1. A password in a URL reaches logs and error text

**Fixed since.** Checked again on 2026-12-22; kept here until you remove it.

**Security. Reproduced.** `str(Request)` drops the query but keeps a username and
password: `GET https://user:pw@h.test/x`. That text goes into the retry log
(`engine/attempts.py`) and into transport errors (`transports/httpx_messages.py`).

- **Affects:** a client whose `HOST` or `host=` contains credentials.
- **Recommendation:** fix. Drop the username and password in `Request.__str__`
  (`messages/request.py`), with a test.

### 2. A subclass's `HEADERS` replace its parent's, but `ERRORS` merge

**Fixed since.** Checked again on 2026-12-22; kept here until you remove it.

**Reproduced.** A client that extends another and sets `HEADERS`, `QUERY_PARAMS` or
`CODECS` silently loses the parent's. `ERRORS` are merged. An author who learned one
rule will expect it of the others.

- **Decision:** merge all four, or document the difference.
- **Recommendation:** merge. Changing it after release would break clients.

### 3. An error rule cannot read an XML error body

**Reproduced.** A function in `ERRORS` receives the raw `Response`, and
`json_or_none()` returns `None` for XML. `error_message` does get the decoded body, so
an XML API can show its message but cannot choose an exception by its error code.

- **Affects:** XML APIs. FRED avoids it only because it needs one error class.
- **Recommendation:** decide before release, because it may change what a rule
  receives. Until then a rule can decode `response.content` itself.

### 4. A broken declaration is found only when it is called

**Reproduced.** An operation with no response model raises `DefinitionError` on its
first call. Building the client does not find it, and neither does `list_operations`.

- **Recommendation:** add a check in `endpoint.testing` that resolves every operation.
  Building each client should stay cheap. This can follow the release.

### 5. A bound argument is still required by type checkers

**Reproduced with mypy.** `worlds.bind(server_id="srv_001").retrieve(world_id="wld_001")`
works when run, but mypy reports `server_id` as missing. `bind` cannot change the
operation's signature. GitHub and Congress avoid this by leaving the inherited
parameter out of the signature, so a caller has to bind it. Minecraft declares it.

- **Decision:** `docs/guides/components.md` already says a bound placeholder "needs no
  parameter", but not what declaring one costs. Minecraft does not follow the rule.
- **Recommendation:** add the type-checking cost to the guide. Then either change
  Minecraft to match or keep it as the example of calls that need no `bind`.

## Possible improvements

None of these blocks a release.

| Found in | Gap | Recommendation |
|---|---|---|
| Scrydex | A spending limit can be passed by concurrent requests. Reserving credits in `on_request` would not be safe either, because a connection that fails never reaches `on_response` to release them. Read | Leave it until a real client needs it. The API's own cap is the hard limit |
| Stripe | msgspec cannot tell `Customer` from a deleted one, because `deleted: true` is not a tag it accepts. `customers.retrieve` chooses the model by hand | Leave it. If a second API needs it, let `response=` take a function |
| Congress | `next_page=next_link` is written 15 times, as a component cannot set a default | Leave it, or add a component default if it annoys you |
| GitHub, NWS, Open-Meteo | Each defines its own alias for a comma-separated list. An operation-wide default was rejected as B-05 | Keep the rejection. The alias is one line |
| Proposal 014 | `follow` and `request` cannot require a media type | Leave it until something needs it |

## Not yet verified

- **Live runs.** `endpoint/examples/<name>/tests/live/` checks Congress, FRED
  and Stripe with your keys.
  Files left by pytest show it was started on 2026-12-21, but not whether the tests
  passed or were skipped. Name each directory to run it, as
  `docs/guides/testing.md` shows.
- **Stripe payment intents.** No live check creates one that succeeds, because it
  cannot be deleted.
- **Congress fixtures** are written by hand, and Stripe's and FRED's JSON and XML
  follow the documentation. Only a live run would notice a renamed field.
- **Linux and macOS.** Every recorded test run was on Windows. The changed CI workflow
  has uncommitted edits, so it has not run as it stands.

## Release

1. See CI pass on Linux, macOS and Windows. `endpoint-required` is the one job to
   require before a merge.
2. Approve the version policy. `docs/compatibility.md` still calls it proposed.
3. Register the name `endpoint` on PyPI. It looked free on 2026-12-21, but only
   registering proves it.
4. Tag and publish `0.1.0`. `docs/compatibility.md` lists the steps.

## Documentation

- **Fixed on 2026-12-21 as recommended: `endpoint/README.md` points to a deleted
  folder.** Its status note links to
  `development/remaining.md` and its layout lists `development/`. The link fails
  `tests/test_docs.py`. **Recommendation:** link the note to "Known limitations" in
  `docs/architecture.md`, and remove the layout line. This file lives outside the
  package, so the README should not link here.

## Limits accepted on purpose

Listed so they are not reported again. `docs/architecture.md` has the full table.

- Declarations are written once per mode, and `endpoint.twin` generates the second.
- XML cannot say whether one element is a list, so an SDK names its lists.
- `StdlibAdapter` checks structure but not the types of simple values.
- Rate limits are reported and never enforced.

Feature ideas and moving the tests into the examples are in
[owner-todo.md](owner-todo.md).
