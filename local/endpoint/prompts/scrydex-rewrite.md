# Rebuild scrydex.py on Endpoint

Build a second version of `scrydex/` in `scrydex-rewrite/`, using `endpoint/`
as its core. Keep the existing SDK. Along the way, log everything in Endpoint
that limits, complicates or blocks the work, and improve Endpoint where the
fix belongs there.

**This run:** Stage `<1, 2 or 3>`. For Stage 3, the game or service: `<name>`

## Goals
- **Prove Endpoint on a real SDK.** Show which parts hold up in real use.
- **Improve Endpoint.** Find what real APIs need that it does not provide.
- **Separate responsibilities.** Endpoint handles general API work. Scrydex
  keeps only what is specific to Scrydex.
- **Leave Scrydex simpler.** Less infrastructure code, same behavior for users.

Quietly coding around Endpoint fails the second goal, even if the code works.

## What belongs where
- **Endpoint:** building and sending requests, authentication, retries,
  timeouts, rate limits, pagination, decoding, error mapping, connections
- **Scrydex:** clients, namespaces and resources, models, enums, the query
  layer, plan and credit rules, local storage, sync and coverage, webhooks,
  images, configuration

If something fits neither, ask whether an unrelated API would need it. If not,
or if you are unsure, it stays in Scrydex.

## Rules
- Do not change `scrydex/`. It is the reference for correct behavior.
- The rewrite has its own environment, imports as `scrydex`, and installs
  Endpoint as an editable dependency.
- Keep the public interface the same. Ask before changing it, even for an
  improvement.
- Do not redesign models, storage or queries. Copy them across where they
  still fit, and note ideas separately.
- Use only Endpoint's public API. Do not use its private code or copy it into
  Scrydex.
- Never add Scrydex-specific code to Endpoint.
- Follow the project's naming, import and layout conventions.
- Work on a branch. Do not merge, push or publish.
- Do not call the live Scrydex API, because calls cost credits. If one is
  truly needed, tell me what it is and what it will cost, then wait.
- Never put keys, team IDs or webhook secrets in code, logs, tests or replies.
- Do not weaken or remove a test, or edit expected output, to make it pass.

## Before you start
- Read the project instructions, Scrydex's source, tests and docs, and
  Endpoint's source and docs.
- Read `endpoint/examples/`. Use `scrydex/` there as a reference for declaring
  the API, not as a replacement for the SDK. Use the others to judge whether a
  need is general.
- Read `endpoint/development/` and `local/tasks/endpoint/`, so you do not log
  known, planned or rejected ideas again.
- Read `gaps.md` and `progress.md` in `scrydex-rewrite/`, if they exist.
- Run both test suites, type checks and linters. Record the results.

## Stage 1: Map and plan
Do not write any SDK code yet. Show me:

1. **A map** of every piece of API infrastructure in Scrydex: what it does,
   what in Endpoint replaces it, and whether the fit is full, partial or missing
2. **Behavior that must not change:** public classes and methods, return types,
   errors, retries, credit use, and what is stored locally
3. **Untested behavior** that needs a test before it is rebuilt
4. **Known gaps** in Endpoint, and which parts of the rewrite they affect
5. **The build order**, in small steps that each leave the rewrite working
6. **Packaging effects**, including new dependencies and how Scrydex will
   depend on Endpoint

Save the approved plan in `progress.md`. Stop and wait for my approval.

## Stage 2: Prove it on one game
1. Add the missing tests in `scrydex-rewrite/`. They must pass against the
   existing SDK first.
2. Build the shared client setup and one game from start to finish, including
   errors, pagination and storage.
3. Run the same tests and recorded or made-up responses against both versions,
   each in its own environment. Both must give the same requests, results,
   errors, stored data and number of billed calls.

Report what worked, what was awkward, and any change to the plan. Stop and
wait for my approval.

## Stage 3: Build the rest
Build only the game or service named above, using the Stage 2 method. Get the
full suite passing, update `progress.md`, then stop.

## When Endpoint gets in the way
Stop and log the problem before writing code around it.

- **Hook exists:** if a public extension point already does the job, use it. If
  it was hard to find, log a documentation issue.
- **Issue:** a bug or small gap with a clear, contained fix. Add it to the
  remaining-work document in `endpoint/development/`, in that document's
  format, with the Scrydex code that exposed it. Then fix it, if the fix breaks
  nothing and adds no dependency.
- **Proposal:** a new feature, breaking change or design change. Use the
  project's proposal skill and save it in `local/tasks/endpoint/NNN-<name>/`.
  Show the code Scrydex needs today, the code it would need with the change,
  and at least one other real API that would benefit. Do not build it until I
  approve it.
- **Scrydex only:** keep it in Scrydex.

If the mechanism is general but the policy is Scrydex's, propose an extension
point in Endpoint and keep the policy in Scrydex.

Commit each Endpoint fix separately, with a test that never mentions Scrydex.
Run Endpoint's full suite and examples before returning to the rewrite.

While a proposal waits, use a small adapter in Scrydex, marked with the
proposal that would remove it. If the only way forward is a large workaround,
skip that part and tell me.

Keep `gaps.md` as an index with one line per gap: what needed it, the decision,
a link to the issue or proposal, any adapter, and its status.

## Report at the end of every run
- What works now, and any behavior that differs, even slightly
- Issues and proposals logged, in the order they should be built
- Changes made to Endpoint
- Every adapter in Scrydex, and what would remove it
- Test results for both packages, compared with the start
- Anything failing, skipped or unverified
- Decisions you need from me

After the last part of Stage 3, also report:
- What Endpoint handles, what stayed in Scrydex, and why
- Lines of infrastructure code in the old SDK and in the rewrite
- **Verdict on Endpoint:** what held up, what did not, and whether it is ready
  for other people to build an SDK on