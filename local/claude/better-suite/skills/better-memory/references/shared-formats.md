# Shared formats

Generated from the suite design. Change the source, not this copy.

## Saved state

<!-- MAP.md # Saved state @ sha256:335de9206d77a0530c53ddaebffac1d1ee1c629f57559c6a604917b8e98c367a -->

Each record owns a different kind of information. Link to another record by ID or reference. Store the underlying requirement, artifact, receipt, or verdict at its source.

Before durable work cites a decision, criterion, plan, or result, put it on an authorized task surface that the successor can open without the current session. Preserve applicable inline decisions there before a planned handoff or context loss and when consequential work first relies on them. The checkpoint save step checks reference reachability. Mark gaps rather than treating conversation-only references as durable evidence.

| Owner | What it stores | When it writes | When it deletes |
| --- | --- | --- | --- |
| Better Planning | The current work breakdown, prerequisites, gate bindings, and item and gate status in one task plan. A gate links to its verification result. | At plan creation, an observed progress change, or an approved scope change. Reconcile against live evidence after resumption before updating status. | Close the plan at task completion. Archive or delete it under the task system’s retention policy or explicit owner authorization. The skill performs no automatic deletion. |
| Better Recovery | A task locator, references to current task artifacts, unresolved operation intents and evidence links, and the first inspection or blocker for the successor. It references the plan and never mirrors its item statuses. | Before an interruption-prone action, after observing its outcome, at a handoff, and after reconciling a stopped run. | Mark the checkpoint closed once resumption is no longer needed and every unresolved operation has an authoritative outcome or an explicit owner disposition. Remove it only under task retention policy or owner authorization after required evidence is retained at its source. |
| Better Memory | Scoped, reusable knowledge with provenance and qualifications. | On capture of a durable discovery, supported lesson, or authorized preference, and on evidence-based correction or archival. | Archive task-scoped entries at task close unless legitimately promoted. Archive superseded entries when replaced. Delete only through owner-authorized maintenance. No automatic deletion. |

If the records disagree, use the authoritative source for the fact. Planning owns current workflow state. Recovery owns the last saved resume record and operation intent. The live service or receipt determines whether an action happened. A new observation can make the plan stale, in which case the acting agent updates the plan rather than promoting the checkpoint into a second plan. Memory owns knowledge entries, but an old entry cannot override current project policy or live task evidence. Correct stale memory independently after checking its source.

The acting agent records closure when the task's required work and gates are satisfied or the owner authorizes a different disposition. Preserve referenced evidence, resolve or record owner dispositions for pending operations, promote or archive task memories, and close the checkpoint and plan. Authorized Git cleanup may remain pending independently. A standalone skill uses the owner or task-system closure signal.

## Shared formats

<!-- MAP.md # Shared formats @ sha256:7389ca565dc0b8a6461985e94e45a12d1edb0c7f97b0ce5d816113b04ef337d2 -->

A format is defined once. Short handoffs may use prose with the same semantics. For structured handoffs, include only the needed format and reachable sources. At build time, ship required excerpts verbatim inside the package. Better Skills records their canonical source revisions and checks the packaged text in its build record. Design links do not become runtime links to siblings. Fields are required unless marked optional. IDs and references are nonempty strings. Use a stable `project_id` from project configuration or the task system across worktrees and agents. Reuse the task system’s `task_id`, or assign one and record it on the task surface. Qualify exported criterion and finding references with project and task context when applicable. Keep local IDs readable and stable while their meaning is unchanged.

Suite CLIs use `0` for success, `1` for invalid content or a missing requested record, `2` for an invocation that could not run or read its input, and `3` for a state conflict. Keep tool-specific payloads. A CLI with a `status` field uses `ok`, `invalid`, `unavailable`, or `conflict` accordingly.

## Knowledge entry

<!-- MAP.md # Knowledge entry @ sha256:b85c06ebbd50ae9dcc3d10a791aef9720eb0f24302c7463540a016016a6e9fce -->

Better Memory owns the knowledge entry. A candidate has `statement`, `scope` (`global`, `project`, or `task`), `confidence` (`supported` or `provisional`), and one or more `source_refs`. Project and task scopes require `project_id`. Task scope also requires `task_id`. Other scope keys are omitted. Optional `applicability` records use conditions. Optional UTC `verified_at` records a documented evidence check, distinct from editing. Storage assigns `id`, positive integer `revision` starting at 1, UTC `created_at` and `updated_at`, and `state` (`active`, `provisional`, or `archived`). Only active entries appear by default. Archived entries have a `reason` and require explicit history access within authorized scope. Source references keep their own access controls. Execution state stays with the task.
