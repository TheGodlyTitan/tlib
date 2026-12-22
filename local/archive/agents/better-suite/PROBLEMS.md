# Better Skill Suite design audit

**Pilot readiness at audit time.** The docs are not ready for a pilot build. First fix how Verification reports a changed target, make Recovery save a current checkpoint at planned handoff, and identify the rules each standalone package must carry.

**Audit limits.** No complete pre-update copy was available in Git history, stashes, local backups, or editor history. The suite is Git-ignored. The older root drafts support partial comparisons for Recovery, Writing, and Agents. Editor history preserves an earlier improvements memo, whose descriptions also provide limited before-state evidence for Memory, Agents, Skills, and Alignment. There is no complete baseline for Performance or Verification. Neither approval input was supplied, the local `improvements-table.md` is empty, and the improvements memo describes proposals. Approval, rejection, deferral, and unapproved-change checks could not be completed. The walkthroughs were traced through the designs for all 14 skills and the five map scenarios. The proposed tools and project fixtures were treated as design inputs.

## High

### P-001: A target change can make a Verification result unusable

- **Type:** inconsistency
- **Where:** [Better Verification, One request and one result](docs/better-verification.md#one-request-and-one-result) and [Workflow and components](docs/better-verification.md#workflow-and-components)
- **Problem:** If the live target changes during a check, a result for the new target fails validation against the original request. Reusing the original label for newly run observations can give a gate evidence for the wrong artifact.
- **Evidence:** The contract and checker require exact request/result target equality. Workflow step 3 allows rechecking on the new target but gives no step for creating a request for it. Planning requires the result to match the exact live target before advancing.
- **Fix:** On a target change, keep the original request and any result explicitly bound to the original target. Create a new request for the new target before returning a verdict on it. Include a fixture that passes the new request and result to a plan gate and rejects the old result there.
- **Status:** fixed
- **Note:** Bound changed targets to fresh Verification requests and added the stale-gate fixture.

### P-002: A planned Recovery handoff can share a stale checkpoint

- **Type:** lost content
- **Where:** [Older Better Recovery, Preparing for Interruption or Handoff](better-recovery.md#2-preparing-for-interruption-or-handoff), [Better Recovery, Stopped-run workflow](docs/better-recovery.md#stopped-run-workflow), and [MAP, Saved state](MAP.md#saved-state)
- **Problem:** The standalone workflow can hand over the latest locator even if the checkpoint predates newer partial work, blockers, or unresolved actions.
- **Evidence:** The older root draft explicitly identifies unfinished work, preserves artifacts, saves the latest valid checkpoint, and flags critical preservation gaps before calling a handoff complete. The current skill says a planned handoff “shares the latest locator.” The map retains the timing requirement to write at a handoff, but the Recovery workflow omits the save and validation step at that point.
- **Fix:** Before sharing the locator, refresh the checkpoint with current work, unresolved operations, and the next permitted action. Read it back, confirm essential references are reachable, and disclose any critical preservation gap.
- **Status:** fixed
- **Note:** Required a refreshed, readable checkpoint and reachable references before sharing a planned handoff.

### P-003: Required standalone excerpts are unspecified by package

- **Type:** standalone gap
- **Where:** [MAP, Saved state](MAP.md#saved-state) and [Shared formats](MAP.md#shared-formats), [Better Skills, Workflow and components](docs/better-skills.md#workflow-and-components), and the affected skill designs
- **Problem:** A builder can ship a skill without a rule it needs and still pass an excerpt check that only compares copies already present. An installed skill cannot open the design map to recover the rule.
- **Evidence:** The map says to ship “required excerpts,” and Skills checks each packaged excerpt against its source. Alignment and Verification explicitly identify the structured verification contract for packaging. Planning's checker needs the active plan format, Memory's CLI needs the knowledge entry format, Git needs the change target format, and Reviewing needs the finding format. Their designs link to the map without marking those sections for their packages. Recovery, Planning, Memory, Alignment, and Verification invoke saved-state rules. The CLI designs use the map's exit convention.
- **Fix:** Add a package-by-package list of required sections for the runtime paths that consume them, including save and close rules, applicable schemas, target identity, and CLI codes. Check the list for missing excerpts as well as stale copies.
- **Status:** fixed
- **Note:** Listed required package excerpts and added a missing-excerpt check.

## Medium

### P-004: Performance has no disposition for a valid but unacceptable result

- **Type:** broken step
- **Where:** [Better Performance, Workflow and components](docs/better-performance.md#workflow-and-components) and [End-to-end example](docs/better-performance.md#end-to-end-example)
- **Problem:** A successful benchmark run can show no gain or reveal a functional regression. The example sends a partial gain to the owner but leaves the resulting code state undefined while that decision is pending, and the workflow gives no disposition for the no-gain or regressed candidate.
- **Evidence:** The workflow attaches the unwind rule to “If a trial fails.” It separately asks the owner before accepting a partial gain or widening scope. In the example the trials finish and support a 12% gain against a 20% goal, so a failed trial cannot supply the missing disposition.
- **Fix:** Specify what to preserve or safely unwind for no gain, an unmet target, or failed functional criteria. Record the actual workspace state and any pending owner decision in the result.
- **Status:** fixed
- **Note:** Defined disposal of failed candidates and the workspace state for a partial gain awaiting a decision.

### P-005: A recovered retry can leave the original attempt unresolved

- **Type:** broken step
- **Where:** [Better Recovery, Stopped-run workflow](docs/better-recovery.md#stopped-run-workflow) and [Components and local state](docs/better-recovery.md#components-and-local-state), and [MAP, Saved state](MAP.md#saved-state)
- **Problem:** An authorized idempotent retry may establish that the intended operation took effect while leaving the original attempt's outcome unknown. Closing the checkpoint then requires a disposition the retry workflow never tells the successor how to record.
- **Evidence:** Step 3 creates a new `unknown` operation linked by `prior_attempt_id` and retains the earlier operation. The helper rejects closure while any `unknown` operation lacks `disposition_ref`. The map requires an authoritative outcome or explicit owner disposition.
- **Fix:** Reconcile every attempt in the chain. Bind authoritative evidence where it establishes an outcome. Where evidence only settles the logical operation, keep the earlier attempt unknown and cite an explicit owner disposition before closure. Add this case to the interrupted-retry fixture.
- **Status:** fixed
- **Note:** Reconcile each retry attempt and cite the owner's disposition for any earlier attempt that stays unknown.

### P-006: Conflicting Verification observations can produce two verdicts

- **Type:** inconsistency
- **Where:** [Better Verification, One request and one result](docs/better-verification.md#one-request-and-one-result), [Workflow and components](docs/better-verification.md#workflow-and-components), and [Build acceptance](docs/better-verification.md#build-acceptance)
- **Problem:** The agent can assign either `fail` or `unverified` when a deterministic requirement has both a credible counterexample and a passing observation for the same target. For a required criterion this changes the overall verdict from `fail` to `incomplete`.
- **Evidence:** Step 2 says both “Applicable failure of a deterministic requirement is a fail” and “Unresolved applicability or inconsistent evidence is unverified.” For example, if a failed NDJSON write leaves a partial file in one valid trial and leaves none in another, the results are inconsistent and the valid counterexample still disproves the requirement. The fixture retains the failed run but specifies no expected status for that case.
- **Fix:** Give a credible, applicable counterexample precedence for a deterministic requirement. Use `unverified` when the apparent failure's applicability or reliability cannot be established. Specify the expected status in both fixtures.
- **Status:** fixed
- **Note:** Kept blocked status independent of requiredness and defined precedence for credible counterexamples.

### P-007: The parser correction has no dispatchable assignment state

- **Type:** broken step
- **Where:** [Better Agents, Workflow and handoff](docs/better-agents.md#workflow-and-handoff), [Components](docs/better-agents.md#components), [End-to-end example](docs/better-agents.md#end-to-end-example), and [MAP, Scenario 4](MAP.md#4-integrate-two-independent-python-changes)
- **Problem:** After the parser candidate is submitted, the permitted correction can neither be redispatched in the documented state nor be assigned to another worker while the original assignment retains the write reservation.
- **Evidence:** The checker rejects proposed assignments unless they are `pending`. A returned candidate is `submitted`, with a reservation held during review. Neither the workflow nor the example defines a correction transition, how the same reservation is used on retry, or when it transfers to a replacement.
- **Fix:** Make the correction dispatchable on the same assignment with its reservation held. Confirm stop and record the disposition of the original worker's edits before replacement. Other assignments wait for release.
- **Status:** fixed
- **Note:** Made stopped corrections dispatchable and recorded approval that the reservation stays with the assignment through correction or replacement.

### P-008: A scoped Git commit can capture unrelated edits in the same file

- **Type:** broken step
- **Where:** [Better Git, Workflow and components](docs/better-git.md#workflow-and-components)
- **Problem:** Path-level staging can collect both a worker's authorized edit and an owner's unstaged edit in the same file. The commit step needs a way to reject or isolate mixed content before committing.
- **Evidence:** Step 3 says to inspect the index and staged diff and “stage only in-scope paths.” Its explicit isolation or pause rule covers unrelated staged edits but gives no staging rule for a path with mixed unstaged edits.
- **Fix:** Require the final staged diff to contain only authorized changes, including within shared paths. Stage selected hunks or use authorized isolation when separation is safe, and pause when it is not.
- **Status:** fixed
- **Note:** Required a final staged-diff check and covered unrelated hunks within a shared file.

### P-009: Exact dirty-state labels lack a canonical fingerprint input

- **Type:** inconsistency
- **Where:** [MAP, Change target](MAP.md#change-target), [Better Git, Workflow and components](docs/better-git.md#workflow-and-components), and [Better Alignment, End-to-end example](docs/better-alignment.md#end-to-end-example)
- **Problem:** Two implementations can produce different IDs for the same snapshot, or treat changes in the index and working tree as the same snapshot. Exact matching then rejects reusable evidence or equates materially different states. The Alignment example cannot fill the shared `target` field with the description it supplies.
- **Evidence:** The map specifies a sorted manifest and a content fingerprint but omits a canonical manifest serialization, fingerprint algorithm, and representation of index versus working-tree entries for the same path. Alignment calls its target “the changed checkout.” Verification compares target strings exactly.
- **Fix:** Define one snapshot manifest encoding and fingerprint method, including how to distinguish index and worktree entries and record scope. Give Alignment an example of the exact target label or a binding from the acting agent.
- **Status:** fixed
- **Note:** Used scoped Git trees from temporary indexes, SHA-256 for a single non-Git file, and updated the target examples.

### P-010: The Memory inventory continuation cannot be invoked

- **Type:** broken step
- **Where:** [Better Memory, Components and persistence](docs/better-memory.md#components-and-persistence) and [End-to-end example](docs/better-memory.md#end-to-end-example)
- **Problem:** The task-close inventory cannot enumerate entries beyond the first page with the documented command.
- **Evidence:** `list --scope SCOPE --limit N` promises continuation by last timestamp and ID, but defines neither an input for the cursor nor an output field that supplies it.
- **Fix:** Add a cursor input and returned cursor or end marker. Keep scope and state filters on each page, and show the task-close example continuing through a second page.
- **Status:** fixed
- **Note:** Replaced paging with a truncated flag and a higher-limit retry.

### P-011: Memory confidence changes have no state transition

- **Type:** inconsistency
- **Where:** [Better Memory, Components and persistence](docs/better-memory.md#components-and-persistence) and [MAP, Knowledge entry](MAP.md#knowledge-entry)
- **Problem:** When later evidence supports a provisional entry, or weakens an active one, `set` can change its confidence without defining whether it changes visibility. A supported entry can remain hidden, or a provisional claim can stay visible by default.
- **Evidence:** `add` maps supported confidence to `active` and provisional confidence to `provisional`. The doc directs confidence changes to an explicit update. `set` accepts the shared candidate but specifies no state transition. The map filters default retrieval by `state`.
- **Fix:** Define the `set` transition between active and provisional for a confidence change, in the same revision-checked transaction. State whether archived entries are eligible for `set`.
- **Status:** fixed
- **Note:** Mapped confidence changes to visibility states atomically and rejected updates to archived entries.

### P-012: The plan checker has no exact history record format

- **Type:** inconsistency
- **Where:** [MAP, Active plan](MAP.md#active-plan), [Better Planning, Components](docs/better-planning.md#components), and [MAP, Scenario 5](MAP.md#5-improve-a-skill-after-a-recurring-missed-gate)
- **Problem:** A standalone structured plan can record the right history in a shape another implementation cannot validate or read. The retrospective walkthrough relies on the historical gate binding.
- **Evidence:** The map describes an optional `history` array with revision, ID, old and new state, and prior references, but supplies no record keys or field types. Planning promises checking of the shared shape and clearing live bindings while retaining old transitions.
- **Fix:** Specify the history object's exact keys, types, and required fields, including how to record a retired gate. Show a passed gate reopening and its old target and result surviving in the history.
- **Status:** fixed
- **Note:** Defined the minimal transition fields and used them in the reopened JSON gate example.

### P-013: Recovery's read errors have overlapping exit-code definitions

- **Type:** inconsistency
- **Where:** [MAP, Shared formats](MAP.md#shared-formats) and [Better Recovery, Components and local state](docs/better-recovery.md#components-and-local-state)
- **Problem:** A caller cannot tell which exit and status pair to expect for an absent or inaccessible checkpoint. With a single path serving as both input and requested record, two implementations can classify the same failure differently.
- **Evidence:** The map assigns `1` to a missing requested record and `2` to an invocation that could not read its input. Recovery's `read PATH` is both a record lookup and a file read, and its acceptance text calls for an explicit missing-storage outcome without giving a mapping.
- **Fix:** Define Recovery's exit and `status` for an absent checkpoint on accessible storage, inaccessible storage, invalid JSON, and an attempted identity change. Match each case to the suite convention and fixture it.
- **Status:** fixed
- **Note:** Specified Recovery exit and status pairs for missing, invalid, unavailable, and conflicting checkpoints.

### P-014: The standalone Skills evaluation still needs suite design inputs

- **Type:** standalone gap
- **Where:** [Better Skills, Workflow and components](docs/better-skills.md#workflow-and-components), [Better Python, Workflow and components](docs/better-python.md#workflow-and-components), and [Better Reviewing, Workflow and components](docs/better-reviewing.md#workflow-and-components)
- **Problem:** The standalone instructions point to the suite loading table, cutover policy, or Writing prose standards during actual workflow steps. These are decision inputs beyond the shared-format excerpts.
- **Evidence:** Skills step 3 derives test prompts from the map's loading table and uses its cutover policy, while step 2 applies linked Writing standards. Python step 2 and Reviewing's prose-reference instructions also point to Writing's core. The designs require installed instructions to use packaged resources, and no step supplies these inputs in the installed package or defines a local substitute for each use.
- **Fix:** For a suite package evaluation, mark its trigger matrix and cutover rules as package or maintainer inputs. For standalone evaluation and prose work, explicitly use supplied package or project criteria and local guidance, or identify the packaged standard required by the step.
- **Status:** fixed
- **Note:** Made suite routing and cutover materials maintainer inputs and gave standalone prose workflows local criteria.

### P-015: Workspace delegation parity is stated without an executable cap check

- **Type:** standalone gap
- **Where:** [MAP, Active workspace skills](MAP.md#active-workspace-skills) and [Better Agents, Components](docs/better-agents.md#components) and [Success criteria](docs/better-agents.md#success-criteria)
- **Problem:** An Agents migration can satisfy the documented checker fixtures while allowing more than three concurrent writers in this workspace.
- **Evidence:** The map expressly keeps the incumbent's three-writer cap for parity. The checker has a caller-supplied `max_parallel` and counts workers, with a special parent writer outside worker slots. The standalone workflow and fixtures give no rule for applying the workspace writer cap or checking it alongside the general worker limit.
- **Fix:** Make the workspace cap an explicit policy input for migration and add a fixture that permits the allowed writer count but rejects an additional writer.
- **Status:** fixed
- **Note:** Added optional max_writers with the incumbent's parent counting rule and a boundary fixture.

## Low

### P-016: The benchmark example's 12% result cannot be reproduced

- **Type:** broken step
- **Where:** [Better Performance, End-to-end example](docs/better-performance.md#end-to-end-example) and [MAP, Scenario 3](MAP.md#3-reduce-python-export-time-with-a-comparable-benchmark)
- **Problem:** A reader can follow the benchmark procedure but cannot compute the example's median paired reduction or check that the discarded run follows its rule.
- **Evidence:** The example names a 20% median paired goal, a warmup violation, and a 12% result. It gives no sample pairs, fixed run count, or actual discard condition. The design's success criteria require reproducibility with the agreed method.
- **Fix:** Supply a small set of baseline and candidate measurements, units, predeclared run count and discard rule, and the resulting median.
- **Status:** wontfix
- **Note:** The benchmark numbers are illustrative.

### P-017: Writing lost an explicit punctuation rule and its exceptions

- **Type:** lost content
- **Where:** [Older Better Writing, Universal Standards](better-writing.md#universal-standards), [Better Writing, Workflow and components](docs/better-writing.md#workflow-and-components), and [Catalog, Better Writing](CATALOG.md#better-writing)
- **Problem:** The catalog still assigns punctuation to Writing, but the new core and reference descriptions provide no punctuation rule a portable builder can implement.
- **Evidence:** The older root draft specifies an em dash prohibition with exceptions for required syntax and quotations. The current design removes the checkers, as the improvements memo's “Keep as is” block requests, and also leaves the underlying rule and its exceptions out of the prose guidance. This loss is against the older draft.
- **Fix:** State the surviving punctuation rule and its exceptions in the core, or record an owner decision to retire the rule and align the catalog.
- **Status:** fixed
- **Note:** Restored the em dash rule with its syntax and exact-quotation exceptions.

### P-018: Delegated budget limits have no overrun procedure

- **Type:** lost content
- **Where:** [Older Better Agents, Resource Management](better-agents.md#resource-management) and [Better Agents, Workflow and handoff](docs/better-agents.md#workflow-and-handoff)
- **Problem:** The current workflow sets budget and escalation inputs but gives the parent no specific instruction for a worker approaching or reaching a limit during execution.
- **Evidence:** The old workflow instructs the parent to compare available observations with limits and narrow, pause, terminate, or seek an approved extension. The new workflow separates estimated and enforceable limits and mentions observed stopping points before dispatch, then moves from dispatch to acceptance. This loss is against the older draft and concerns the action at the limit.
- **Fix:** Add a short coordination rule for observing available limit signals and pausing or narrowing work when a limit is reached. Require the relevant approval before extending it.
- **Status:** fixed
- **Note:** Specified parent actions at the worker's authorized limit and approval for extensions.

### P-019: The Retrospection example rules out a cause without an observation

- **Type:** broken step
- **Where:** [Better Retrospection, Workflow and components](docs/better-retrospection.md#workflow-and-components) and [End-to-end example](docs/better-retrospection.md#end-to-end-example)
- **Problem:** The walkthrough claims an unavailable test runner was ruled out without showing that the runner could execute the combined-target check when it mattered.
- **Evidence:** Step 2 requires a supported comparison and uncertainty when alternatives cannot be distinguished. The example provides a valid worker-local result and its use at the wrong gate, then says the agent rules out runner unavailability using the reference. A worker-local result only establishes availability for that worker check.
- **Fix:** Cite a contemporaneous combined-target runner observation, or leave runner availability unresolved while retaining the supported wrong-gate finding.
- **Status:** fixed
- **Note:** Left combined-target runner availability unresolved in the example.

### P-020: The improvements memo describes resolved issues as current

- **Type:** inconsistency
- **Where:** [Better Suite Improvements, Better Recovery](better-suite-improvements.md#better-recovery), [Better Performance](better-suite-improvements.md#better-performance), and [Suite-Wide Improvements](better-suite-improvements.md#suite-wide-improvements)
- **Problem:** A reader using the memo to plan the pilot can mistake pre-update observations for remaining design gaps and propose duplicate or incompatible changes.
- **Evidence:** The memo says Recovery has no `artifact_refs` and no new retry intent. The current Recovery doc defines both. The memo also says there is no Git / Performance relationship and Recovery uses `project_key`. The map has the relationship, and the Recovery schema uses `project_id`.
- **Fix:** Date the observations to their source draft and mark the confirmed examples as implemented in the current text. Keep their approval status separate until the decision record is available.
- **Status:** fixed
- **Note:** Added a dated historical note at the top of the improvements memo and preserved its entries.

## Checks with no problems

- All 67 Markdown links and section anchors in the 14 current skill designs, map, catalog, schema, and improvements memo resolved.
- All 14 catalog entries map to an ownership row and an existing design. The three Build now entries match the first stage in the map. The acting agent retains gate authority, and the collaboration rows are optional.
- The one-sentence Writing walkthrough completes with the core alone. The Reviewing example produces a blocking finding for the required null case and records a separate result for its repair. Python and Refactoring keep scoped language checks, behavior preservation, and benchmark assessment with their respective owners.
- The lost-response portion of the CSV walkthrough preserves the operation's correlation reference, uses Memory to locate the status endpoint, and uses the live receipt as proof. The JSON and CSV gates use their own criteria and targets.
- The documented “Keep as is” architectural decisions survive where directly verifiable. Examples include Memory's single SQLite helper and scope-versus-authorization rule, Recovery's single-successor and one-file model, Verification's four criterion statuses and advisory aggregation, Planning's acting-agent gate authority, and Writing's two references with no script or saved state.
