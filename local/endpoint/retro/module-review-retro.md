# Retrospective: module review 021

Run on 2026-12-23, over `endpoint/src/endpoint`. Plan:
[021-module-review.md](../tasks/021-module-review.md).

**Sources.** `(files)` = counted by script from the reports, git or the session
logs. `(memory)` = my recollection. `(estimate)` = judgement or a rough count.
Times are UTC-5.

**In short.** The proof rules worked: nearly every finding was real. The filter
for *worth* did not: 286 of 287 findings survived, 262 of them low. Verification
earned its cost on the fixes, not on the findings. The main waste was one agent
per small module.

## 1. Numbers

### Work and cost

| Step | Agents | Modules each | Model | Tokens | Active minutes, summed | Clock |
|---|---|---|---|---|---|---|
| Trial hunt | 3 | 1 | 2 Opus, 1 Sonnet | 369k | 52 | 08:46-09:04 |
| Trial verification | 1 | 3 reports | Opus | 180k | 25 | 08:58-09:23 |
| Hunt, one agent per module | 49 | 1, two later given more | 46 Sonnet, 3 Opus | 5,438k | 560 | 09:03-14:26 |
| Hunt, by directory | 14 | 2 to 10 | Sonnet | 2,398k | 372 | 14:07-16:27 |
| Final verification | 10 | 6 to 25 reports | 8 Sonnet, 2 Opus | 2,112k | 304 | 16:27-18:46 |
| Web lookup started by a hunter | 1 | - | Haiku | 11k | 0 | 10:18 |
| Combining | 0, done by me | all | Opus | not comparable, see below | about 6 | 18:47-18:53 |

All `(files)`. 78 agents, about 10.5M tokens.

- **Tokens** are each agent's final context size, the figure the harness
  reports. Rereads of cached context add about 171M more `(files)`.
- **Combining** wrote 25k tokens in 9 turns, with a context of up to 250k
  `(files)`.
- **At once:** I kept to three agents `(memory)`. The logs show up to five
  overlapping, counting agents that were stalled `(files)`.
- **Elapsed:** 10 h 7 min, of which about 2 h 45 min was lost to two usage limits
  `(files)`.

### Findings

| Type | Raised | Confirmed | Revised | Rejected | Medium at the end | Low at the end |
|---|---|---|---|---|---|---|
| bug | 116 | 67 | 49 | 0 | 15 | 101 |
| test | 105 | 98 | 7 | 0 | 2 | 103 |
| contract | 57 | 48 | 9 | 0 | 6 | 51 |
| performance | 6 | 3 | 3 | 0 | 1 | 5 |
| simplicity | 3 | 2 | 0 | 1 | 0 | 2 |
| boundary, naming | 0 | - | - | - | - | - |
| **Total** | **287** | **218** | **68** | **1** | **24** | **262** |

| Severity | As raised | After verification |
|---|---|---|
| high | 1 | 0 |
| medium | 44 | 24 |
| low | 242 | 262 |

All `(files)`.

- **Merged:** 4 findings are fixed by another finding's change `(files)`.
- **Elsewhere entries:** 53: 45 confirmed, 7 revised, 1 rejected. 45 were covered
  by a finding and 7 became findings, one of them medium `(files)`.
- **Mutations:** about 1,770 rows, some of them baselines. Roughly 1,220 caught
  and 550 survived `(estimate, matched on the wording of the result)`.
- **Modules with no findings:** 43 of 141 `(files)`. Of those, 36 had no
  Elsewhere entry of their own either.
- **Clean modules later shown to have a problem:** at least 4 `(files)`:
  `auth.renewable` (engine.renewal-E1), `testing.async_transport`
  (testing.transport-01), `operations.decorators` (mounts.decorators-E1) and
  `operations.awaited` (operations.blocking-01, the same fault in its twin).

### Verification still incomplete
- Every finding has a verdict `(files)`. **All fixes together were never run.**
- The accepted answer to D3 (refuse placeholders in `request` paths too) is my
  own extension. It has no code and no test.
- Not tried: HTTP/2, Emscripten, Expat before 2.4.1, stream reads after closing
  on Linux. The two suspected flaky tests have no proven cause.
- 32 concerns stand under "Unproven" in 25 reports `(files)`. The plan does not
  list them. That is an omission of mine.

## 2. Quality

### Five most valuable findings

| Finding | What led to it |
|---|---|
| transports.httpx_messages-01: a lent client's `params` wipe the query, API key included | A probe over a loopback server that set an option the guide invites users to set `(files)` |
| cache.sqlite-01: `close()` during use crashes Python | A stress script testing the class's own claim that threads may share a store `(files)` |
| messages.stream-01: a read after `break` returns nothing, silently | The async reviewer tried it, saw an error, then checked the blocking twin and filed Elsewhere `(files)` |
| messages.response-01: `Link` headers misread, so paging goes wrong | A table of odd headers run against the regular expression, checked with RFC 8288 `(files)` |
| engine.hops-03 and engine.requests-04: nothing guards a second token renewal, or credentials sent to another site | Mutations that the suite did not catch `(files)` |

The pattern: **test what the docstring or guide promises, with real I/O and odd
input.** None came from reading for style, naming or structure.

### Why findings were revised (75, Elsewhere included)

| Cause | Count | IDs |
|---|---|---|
| Severity too high, nothing else wrong | 20 | adapters.dictionary-01, fields-01, generics-01, libraries-01, msgspec-01, msgspec-02, pydantic-01, base-E1, dumping-E2, structure-E2; binding.resolve-01; engine.hops-04; errors.request-01, transport-01, rules-E1; messages.options-01, request-01, request-06; params.base-01, base-02 |
| **Fix harmful or broken as written** | 15 | adapters.fields-03, generics-03, structure-01, structure-03; clients.base-04, base-05, checks-02, checks-03; codecs.form_codec-02; messages.origins-01, response-01, stream-02; mounts.mount-02; transports.httpx_messages-01, -02 |
| Trade-off or claim wrong | 11 | adapters.msgspec-04, pydantic-02, pydantic-05, structure-04, structure-06; auth.basic-01; codecs.xml_builder-01; engine.exchange-02, hops-02, requests-01; messages.stream-01 |
| Fix incomplete | 10 | adapters.structure-08; binding.generics-01; clients.checks-01; engine.requests-02; messages.lines-E1, stream-E1; testing.router-01, transport-01; twin-01, -02 |
| Smaller or better placed fix | 8 | adapters.libraries-03; engine.attempts-01, exchange-01, requests-03; messages.template-03; mounts.decorators-01; operations.base-02, paged_call-01 |
| Duplicate or wrong owner | 7 | adapters.structure-02; engine.hops-01; messages.lines-01, response-02, response-04, response-E1; params.query-01 |
| Proposed test hangs or fails lint | 3 | engine.drivers-01, renewal-01, parts-02 |
| Severity too low | 1 | messages.template-02 |

Counts `(files)`, grouping by main cause `(estimate)`. Rejected: messages.query-05
(a harmless redundant check) and auth.none-E1 (type checkers already refuse it).

### True but probably not worth fixing `(estimate)`
- Rare generics: adapters.fields-03, generics-04, generics-05.
- Bodies nested thousands deep: adapters.pydantic-06, stdlib-02, dictionary-02,
  libraries-02, msgspec-03.
- `twin` cases that nothing uses: twin-02, -03, -04.
- Many of the 103 low test gaps. A surviving mutation proves a gap, not that the
  gap matters.

### What paid off

| Check or proof | Result |
|---|---|
| Correctness, with a script | 116 findings and most of the mediums |
| Mutations | 105 findings, 103 low. Two guard credentials |
| Contract | 57 findings, mostly wording. Best when it led to a script |
| Performance | 6 findings, one of them exponential time (adapters.structure-06) |
| Simplicity | 3 findings, one rejected |
| Boundaries, naming | **0 findings from 141 modules** |

Counts `(files)`. "Considered and kept" holds about 637 entries `(files)`. I did
not use them when combining.

### Verification
**Caught:** 25 fixes that were harmful or incomplete. The worst would have printed
a password that is hidden today (messages.origins-01), broken `base_url`
(transports.httpx_messages-01) or looped forever (mounts.mount-02).

**Probably missed** `(estimate)`:
- **Worth.** Two rejections in 340 is too few to be a real test of value.
- **Severity stayed uneven.** codecs.form_codec-01 is one wrong sentence in a
  docstring and is medium. adapters.structure-E1 is still medium while the
  finding that owns it, adapters.fields-01, is low.
- **Conflicts between groups**, since each verifier ran only its own group.

### Model and size

| Hunters | Modules | Lines | Findings | Medium | Tokens per finding |
|---|---|---|---|---|---|
| Sonnet, one module | 47 | 2,599 | 128 | 9 | 40k |
| Sonnet, directory | 85 | 8,174 | 128 | 10 | 19k |
| Opus, one module | 5 | 1,046 | 26 | 4 | 26k |

`(files)`. The four modules added to the `auth.api_key` agent are left out.
Directory agents cost half as much per finding, but found one per 64 lines
against one per 20. The directories differ, so this does not prove lower quality.
11 of the 26 Opus findings were revised, against about a fifth for Sonnet, but
Opus had the hardest modules. Medium findings rise with size: 3 in 51 modules
under 50 lines, 6 in the 8 modules over 200. **Module size predicts value better
than model tier does.**

## 3. Process

### Failures and interruptions
- **Two usage limits** cut off six agents, three hunters and three verifiers
  `(files)`. All resumed with their context, and no agent was replaced.
- **The three verifiers had saved no verdicts** when they stopped, though their
  scripts survived `(files)`.
- **One context compaction** of mine, at 368k tokens `(files)`. The summary held,
  because the state was in files.
- **Repeated hand-backs:** one verifier reported twice, and each finished agent
  also sent a notice. That cost turns, not work.

### My mistakes
1. **I started 49 single-module agents.** Grouping by directory was possible from
   the start. The owner had to ask for it.
2. **I gave hunters a wrong test command.** `PYTHONPATH` does not make pytest use
   a changed copy here, so mutations could have "survived" falsely. I found out
   mid-run by breaking a copy on purpose. An audit suggests no result was
   affected, and the sweep reran the survivors `(memory)`.
3. **`known.md` first lost its learnings** to a bad edit. Fixed before use
   `(memory)`.
4. **`ledger.py` counted the reviewers' severities**, not the verified ones, until
   I fixed it `(memory)`.
5. **I told the owner that no redirect carries credentials elsewhere.** Cookies
   do. I corrected it `(memory)`.
6. **I noticed proposal 022 only while combining**, though it had been in the
   folder since 17:08 `(files)`. It overlaps four findings.
7. **I told every verifier that ruff passes.** It passes only for the folders CI
   checks, so three verifiers stopped to report 46 old errors.

### Instructions

| Line | Problem |
|---|---|
| "Medium or high needs a real caller, an example client or a named API" against "medium = ... a misleading contract on a public name" (`brief.md`, mine) | They contradict each other. 29 severities changed, 26 of them from medium to low |
| "the agent that reviews that module settles the ones already there" (prompt) | Fails when that module is already reviewed. At least 6 of the 8 entries no finding covered had to be settled later `(estimate)` |
| "Use one agent for each batch of about five module reports" (prompt) | Would have needed about 28 verifiers. I used 10 |
| "save each as it is finished" (prompt, for hunters) | Hunters did. `verify.md` said "Save verdicts after each report" and three verifiers ignored it |
| "Do the work yourself: do not spawn agents" (`brief.md`) | Broken once, for a web lookup, because that hunter had no fetch tool |
| "There is no target number" (prompt) | Followed to the letter, but nothing says when a true finding is too small to report |
| Missing | How to treat a proposal that appears during the run, and what to do with "Unproven" |

### Departures from the prompt
- **No stop after the trial, and one sweep at the end:** the owner asked for both.
- **Larger verification batches, by directory:** cheaper, and shared causes showed
  up inside a batch.
- **Fixes run together per group:** my addition. It found most of the conflicts.
- **I edited the prompt file** to match the owner's changes.

### Cross-module problems and duplicates
Elsewhere worked: 52 of 53 entries were real. But 48 came from single-module
agents and only 5 from directory agents `(files)`, so grouping removes most of
the need. Three families were found again and again: `RecursionError` in the
adapters, NaN, and values that skip `query_scalar`.

### Manual work a script should do
Ledger, counts, Elsewhere resolution, placing every finding in a phase, and
listing files per phase. I wrote scripts for all of these during the run. Still
manual: grouping causes, checking owners, and finding stale owner lines.

### Where the owner stepped in
Six times `(files)`: approving the run with three new rules, moving verification
to the end, asking for fewer and cheaper agents, pausing, resuming after the
limit, and accepting the 27 decisions. The last could have been shorter: about 20
of the 27 had an obvious answer `(estimate)`.

## 4. Context use

| Read by each hunter, on average | Characters | Needed? `(estimate)` |
|---|---|---|
| Source | 35k | Yes |
| `known.md` | 15k | About a tenth. It covers the whole package |
| Other module reports, its own included | 10k | Partly |
| `brief.md` | 7k | Yes |
| Standards (`python-coding`) | 6k | Hardly. No naming, boundary or style finding came of it |
| `elsewhere.md` | 6k | Only the rows about its modules |
| Output of its own scripts and searches | 79k | Mixed. The largest share |

Sizes `(files)`. `known.md` alone was read by 66 hunters, about 1M characters.

**Worked out separately by many agents** `(memory)`, and worth supplying once:
- a tested way to copy the package, mutate it and run the suite
- a loopback server and mock client to probe with
- which modules call which (`clients.base` was opened in 21 calls, `messages.response` in 20 `(files)`)
- how blocking and async twins pair up

## 5. Recommendations

| # | Problem | Evidence | Change | Where |
|---|---|---|---|---|
| 1 | Too many true but trivial findings | 262 of 286 are low, 2 rejections in 340 | Add a "worth fixing" test: who meets it, and is the fix smaller than the harm? Put the rest in a one-line "Minor" list with no fix, and verify only by sampling | `hunting.md`, `verifying.md` |
| 2 | One agent per small module wastes tokens | 40k tokens per finding against 19k | Group by directory from the start, up to about 1,000 lines. Give modules over 200 lines, and those handling credentials or I/O, their own agent | `SKILL.md` |
| 3 | Severity rules contradict | 29 severities changed | One table with examples. Medium needs a named caller, with no exception for wording | `hunting.md` |
| 4 | Fixes break things | 25 of 75 revisions | Require each fix to be tried on odd inputs that work today and in both blocking and async form. Keep fresh verification of every medium fix | `hunting.md`, `verifying.md` |
| 5 | Every agent built its own test bench, and mine was wrong at first | `PYTHONPATH` mistake | Ship `mutate.py` and `probe.py`. Prove the bench with a broken module before starting any agent | script |
| 6 | Fixes never run together | Whole-plan status | Keep fixes as patches, and add a last step that applies them all and runs every check | `verifying.md`, script |
| 7 | Lost work at limits | 3 verifiers with no verdicts | Verdicts go to file after each report, and the orchestrator checks that the first one exists | `verifying.md` |
| 8 | Shared reading is too wide | `known.md` about 1M characters in total | A script gives each agent only the known items, Elsewhere rows and callers for its modules. Drop the standards unless style is in scope | script, `SKILL.md` |
| 9 | Boundary and naming checks found nothing per module | 0 of 287 | Replace them with one package-wide pass over the import map and public names | `SKILL.md`, `hunting.md` |
| 10 | Late surprises when combining | Proposal 022, 32 unproven concerns, 27 decisions | Before combining, list new proposals and collect "Unproven". Ask the owner only about real choices, and list the obvious ones as defaults | `SKILL.md`, template |

### Keep as it is
- **Evidence for every finding, with the script in the report.** Nearly every
  rerun reproduced the behavior.
- **A fresh agent that tries to prove findings wrong.** It stopped 15 harmful fixes.
- **Elsewhere, one owner per change, and listing every mutation.** The owner added
  these rules, and all three helped.
- **A frozen snapshot, and state in files.** Both limits and one compaction cost
  time, not results.
- **Fixed headings that a script can read.** They made the ledger, the
  completeness check and this file possible.
- **A trial first.** It showed that severity and trade-offs were the weak spots.
