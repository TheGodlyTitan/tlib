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

## Verification request and result

<!-- MAP.md # Verification request and result @ sha256:d80072220040cc93f204ea5339812f1527bebf743d79dee0b109a83a106f0282 -->

Better Verification owns the canonical request, result, and evidence formats. Use them for a claim about a target under named criteria. The request’s criteria can be produced by Alignment or taken directly from an authoritative source. For an integrated target, a worker result is prior evidence only after each applicable observation is tagged with its criterion ID. A different target requires an applicability judgment. An active plan, review finding, or recovery checkpoint can reference the result. Their own statuses still serve their distinct jobs.

An adopted criterion comes from the owner’s request, an applicable authoritative project requirement, or an owner-approved proposal. Record the source for every gate criterion. An agent can check exploratory criteria, but they cannot satisfy a gate before adoption.

## Active plan

<!-- MAP.md # Active plan @ sha256:ab7a4a8d49fdb2440eabb1327a058911c1acfe0b6b637d5e66d10bbace9511b7 -->

Better Planning owns the plan. A structured plan has `task_id`, positive integer `revision`, `objective`, `requirements_ref`, `items`, and `gates`. Use the task system’s stable ID or assign one for a standalone plan. Put directly supplied criteria in a named section of the task record so `requirements_ref` is resolvable. Bump the revision after any edit to the plan. Item and gate IDs share one namespace and retain their meaning across revisions.

- Each item has `id`, `objective`, `deliverable`, `requires` (item or gate IDs), and `state` (`pending`, `active`, `blocked`, `done`, or `dropped`). Optional `result_ref` cites the artifact. Blocked items include a `note`. Dropped items require `decision_ref` and do not satisfy prerequisites. Revise affected dependencies. An approval item cites `decision_ref` when done.
- Each gate has `id`, `requires` (item or gate IDs), `scope`, `criterion_ids`, `state` (`pending`, `blocked`, or `passed`), and optional `target` and `result_ref`. A blocked gate includes a `note`. Resolve `target` against live state before requesting checks. A passed gate requires the target and a result reference showing every criterion for that gate passed. Only already adopted criterion IDs are allowed. A non-verification prerequisite, such as an approval, is a plan item completed by recording its authoritative decision reference. Material scope changes return to the owner.
- A runnable item has its prerequisites done or passed. Recheck an evidence gate’s target before relying on it. If prerequisites, criteria, or target invalidate the evidence, reopen the gate, clear its current result binding, pause affected active work, and reassess completed dependents. Preserve old bindings in the task system’s revision history, or the optional `history` array below. `closed` optionally records closure as a boolean. Every undropped item and remaining gate must be satisfied unless an optional `closure_ref` cites an explicit owner disposition.
- Each `history` object has `revision` (the positive integer plan revision recording the change), `id` (the item or gate ID), and `from` and `to` (states from that item's or gate's vocabulary). Use null `to` for a gate retired by waiver. Use `prior_target` and `prior_result_ref` when the change clears those bindings. Historical IDs may refer to a retired gate.

## One request and one result

<!-- docs/better-verification.md # One request and one result @ sha256:7fa717f0c622a2881e273b0bfd1b7de4ce16b74fec66c6e22a029e461c55b1f1 -->

Every caller uses the same fields. A short request or result can express them in ordinary prose. Use the JSON fields below when the caller needs structured data.

| Format | Fields |
| --- | --- |
| Request | `scope` names the verdict boundary. `target` identifies the deliverable or state to judge. `criteria` lists `id`, `requirement`, and the boolean `required` for each criterion, with `source` when it helps establish authority. Optional `prior_evidence` lists evidence items with the `criterion_id` each item could support. |
| Result | `scope` and `target` identify what was judged. `verdict` is `pass`, `fail`, or `incomplete`. `results` contains one row per criterion with `id`, `status`, and `evidence`. A `note` explains any blocked or unverified row. |

Each JSON document is an object. `criteria`, `results`, `evidence`, and optional `prior_evidence` are arrays of objects. Each row has an `evidence` array: nonempty for `pass` and `fail`, otherwise possibly empty with a required `note`. Other fields are nonempty strings except boolean `required`. Unknown field names are invalid. The checker compares scope, target, and IDs exactly. Use the change target format and observe actual state separately. Each `prior_evidence` item refers to a request criterion. If used, copy or cite the observation in the corresponding result row.

Each evidence item records the `observed_target`, `source`, and `observation`. Include the command, working directory, outcome, and relevant environment in the source or cited run record for executable checks. For manual checks, cite the inspected location and report what was observed. If evidence from a different target applies, preserve its original target and add an `equivalence_reason` detailing why it supports this one. Judge scope, criterion, inputs, configuration, and environment before reusing evidence. The same fields cover manual observations, executable checks, and prior evidence regardless of which skill requests the verdict.

This section is the canonical contract. If a skill supports structured verification, ship a verbatim build-time excerpt inside its package using the provenance rule. Update excerpts when the canonical contract changes. Small inline checks need only the fields relevant to the reader.

| Criterion status | Meaning |
| --- | --- |
| `pass` | Applicable evidence supports the criterion. |
| `fail` | Applicable evidence contradicts the criterion. |
| `blocked` | A prerequisite, capability, or approval needed for this check is unavailable. This status applies to required and advisory criteria. Describe what would unblock it. |
| `unverified` | The check has yet to run or available evidence is inconclusive. Identify the outstanding check. |

For required criteria, any failure makes the overall verdict `fail`. Otherwise, a blocked or unverified required criterion makes it `incomplete`. Every required criterion must pass for an overall `pass`, and the request must include at least one required criterion. Report advisory findings without changing the verdict.

For example, `CSV-1` blocked by an unavailable fixture needs a row-level note and can have empty evidence. An observation for `repo:R@<full-revision>:clean` cited for `repo:R@<full-revision>:snapshot:worktree:<tree-id>` needs a justified equivalence reason. Substitute the actual full revision and Git tree ID.
