# Better Skill Suite design map

This map covers all 14 catalog skills. **Build now** and **Later** indicate build order only. Every skill is independently usable. The three former proposals are accounted for in the catalog: workflow belongs to Better Planning, worker context belongs to Better Agents, and ordinary research uses the host’s tools.

## Ownership

| Skill | Owns | Build priority |
| --- | --- | --- |
| [better-alignment](docs/better-alignment.md) | Interpretation of owner intent, requirements, assumptions, agreed criteria, and decision records. The owner makes reserved decisions. | Build now |
| [better-verification](docs/better-verification.md) | Check selection, evidence applicability, and a criterion-by-criterion verdict on a named target. | Build now |
| [better-recovery](docs/better-recovery.md) | Durable execution checkpoints and reconciliation when a stopped run passes to a new agent. | Build now |
| [better-planning](docs/better-planning.md) | Work breakdown, task prerequisites, gate conditions, and active workflow progression in the plan. The acting agent applies gates. | Later |
| [better-agents](docs/better-agents.md) | Whether and how to delegate, worker brief and context, assignments, dispatch readiness, resources, and worker acceptance. | Later |
| [better-memory](docs/better-memory.md) | Durable knowledge entries, scope, provenance, retrieval, and maintenance. | Later |
| [better-writing](docs/better-writing.md) | General prose standards, composition and editing, register, and fidelity to supplied facts. | Later |
| [better-reviewing](docs/better-reviewing.md) | Artifact quality judgments, independent inspection, defect findings, severity, and actionable feedback. | Later |
| [better-retrospection](docs/better-retrospection.md) | Analysis of agent execution, recurring failures, and evidence-backed lessons and improvement proposals. | Later |
| [better-skills](docs/better-skills.md) | Packaging, trigger descriptions, evaluations, and authorized maintenance of skills. | Later |
| [better-python](docs/better-python.md) | Python implementation conventions and language-specific checks. Project sources retain authority over project policy. | Later |
| [better-git](docs/better-git.md) | Repository state, worktrees, commits, safe preservation, and integration operations. Git is the source of repository truth. | Later |
| [better-refactoring](docs/better-refactoring.md) | Methods for behavior-preserving structural transformations within an explicit boundary. | Later |
| [better-performance](docs/better-performance.md) | Performance measurement, profiling, optimization, and interpretation of benchmark comparisons against the agreed objective. | Later |

Better Reviewing reports quality and defects. Better Verification checks claims against criteria for a named target. Better Retrospection produces the lesson. Better Memory stores eligible knowledge. Better Skills applies approved changes to a skill. Better Python sets language conventions, and Better Refactoring directs the transformation. For general prose standards, other designs link to [Better Writing](docs/better-writing.md#workflow-and-components).

## Saved state

Each record owns a different kind of information. Link to another record by ID or reference. Store the underlying requirement, artifact, receipt, or verdict at its source.

Before durable work cites a decision, criterion, plan, or result, put it on an authorized task surface that the successor can open without the current session. Preserve applicable inline decisions there before a planned handoff or context loss and when consequential work first relies on them. The checkpoint save step checks reference reachability. Mark gaps rather than treating conversation-only references as durable evidence.

| Owner | What it stores | When it writes | When it deletes |
| --- | --- | --- | --- |
| Better Planning | The current work breakdown, prerequisites, gate bindings, and item and gate status in one task plan. A gate links to its verification result. | At plan creation, an observed progress change, or an approved scope change. Reconcile against live evidence after resumption before updating status. | Close the plan at task completion. Archive or delete it under the task system’s retention policy or explicit owner authorization. The skill performs no automatic deletion. |
| Better Recovery | A task locator, references to current task artifacts, unresolved operation intents and evidence links, and the first inspection or blocker for the successor. It references the plan and never mirrors its item statuses. | Before an interruption-prone action, after observing its outcome, at a handoff, and after reconciling a stopped run. | Mark the checkpoint closed once resumption is no longer needed and every unresolved operation has an authoritative outcome or an explicit owner disposition. Remove it only under task retention policy or owner authorization after required evidence is retained at its source. |
| Better Memory | Scoped, reusable knowledge with provenance and qualifications. | On capture of a durable discovery, supported lesson, or authorized preference, and on evidence-based correction or archival. | Archive task-scoped entries at task close unless legitimately promoted. Archive superseded entries when replaced. Delete only through owner-authorized maintenance. No automatic deletion. |

If the records disagree, use the authoritative source for the fact. Planning owns current workflow state. Recovery owns the last saved resume record and operation intent. The live service or receipt determines whether an action happened. A new observation can make the plan stale, in which case the acting agent updates the plan rather than promoting the checkpoint into a second plan. Memory owns knowledge entries, but an old entry cannot override current project policy or live task evidence. Correct stale memory independently after checking its source.

The acting agent records closure when the task's required work and gates are satisfied or the owner authorizes a different disposition. Preserve referenced evidence, resolve or record owner dispositions for pending operations, promote or archive task memories, and close the checkpoint and plan. Authorized Git cleanup may remain pending independently. A standalone skill uses the owner or task-system closure signal.

## Relationships

Each row defines one exchange between a pair. The arrows identify the data flow. **Optional** means the counterpart need not be installed. A condition attached to a task or a gate can still be required. The acting agent can use project artifacts and available tools directly, and records any capability gap. No counterpart grants additional permissions.

| Pair | Direction and payload | Dependency |
| --- | --- | --- |
| Alignment / Planning | Alignment → Planning carries accepted criteria and constraints. Planning → Alignment raises a consequential scope or priority choice. | Optional |
| Alignment / Verification | Alignment → Verification carries adopted criteria. Verification → Alignment flags conflicting evidence of intended criteria or a material ambiguity needing an owner decision. | Optional |
| Alignment / Recovery | Recovery → Alignment supplies disputed requirement or decision references. Alignment → Recovery supplies a resolved reference after the owner decides. | Optional |
| Alignment / Performance | Performance → Alignment brings measurement conditions and trade-offs that need agreement. Alignment → Performance supplies the agreed target and correctness constraints. | Optional |
| Planning / Agents | Planning → Agents supplies ready work items and prerequisites. Agents → Planning returns assignment outcomes and candidate artifact references, leaving plan status to the acting agent. | Optional |
| Planning / Verification | Planning → Verification requests checks for the gate’s scope, target, and adopted criteria. Verification → Planning returns the shared result. | Optional |
| Planning / Recovery | Planning → Recovery supplies the plan reference, pending gates, and step dependencies. Recovery → Planning supplies reconciled checkpoint references and resume constraints. | Optional |
| Planning / Git | Planning → Git supplies the applicable integration order and permission to proceed as recorded by the acting agent. Git → Planning returns the combined target. | Optional |
| Agents / Git | Agents → Git requests isolation for a defined assignment. Git → Agents returns a workspace and baseline reference. The parent returns accepted artifacts to the acting agent for integration. | Optional |
| Agents / Memory | Agents → Memory supplies a scoped lookup query. Memory → Agents returns allowed entries and references for possible inclusion in the brief. | Optional |
| Agents / Reviewing | Agents → Reviewing supplies an artifact target and review scope. Reviewing → Agents returns defect findings for assignment acceptance or correction. | Optional |
| Agents / Verification | Agents → Verification supplies worker criteria, target, and evidence. Verification → Agents gives a scoped verdict for the parent’s acceptance decision. | Optional |
| Agents / Recovery | Agents → Recovery supplies brief, observed worker state, workspace, artifact, and reservation references for a successor. Recovery records references without taking over live workers. | Optional |
| Recovery / Git | Recovery → Git requests live repository observations or preservation. Git → Recovery returns the actual target and dirty-state observations or a preservation reference. | Optional |
| Recovery / Memory | Recovery → Memory supplies `project_id`, `task_id`, and a query from the operation’s context. Memory → Recovery returns scoped entries to guide inquiry. Live observations establish progress. | Optional |
| Recovery / Verification | Recovery → Verification requests checks on observed live state and supplies any applicable prior evidence. Verification → Recovery returns the shared result. | Optional |
| Git / Verification | Git → Verification supplies the exact candidate or integrated target and state. Verification returns a verdict to its requester. The acting agent applies any plan gate before requesting further Git operations. | Optional |
| Git / Performance | Performance → Git requests baseline and candidate isolation when needed. Git → Performance supplies workspace and target references for comparable trials. | Optional |
| Python / Reviewing | Python → Reviewing supplies the applicable Python rules and check observations. | Optional |
| Python / Verification | Python → Verification supplies language-specific check observations and their targets. | Optional |
| Python / Refactoring | Python → Refactoring supplies runtime, typing, and project conventions relevant to the transformation. | Optional |
| Refactoring / Performance | Performance → Refactoring supplies a measured hotspot and permitted structural scope. Refactoring → Performance returns the affected surface and preserved behavior for remeasurement. | Optional |
| Refactoring / Verification | Refactoring → Verification supplies changed surface, preserved criteria, and baseline or candidate observations. Verification → Refactoring returns regression evidence and gaps. | Optional |
| Performance / Verification | Performance → Verification supplies benchmark method, conditions, and observations for the candidate target. Verification → Performance gives the result against the agreed target and correctness criteria. | Optional |
| Reviewing / Verification | Reviewing → Verification supplies reproducible findings when a reported fix or claim needs checking. Verification → Reviewing supplies a check result if the reviewer needs to close that finding. | Optional |
| Retrospection / Planning | Planning → Retrospection supplies the original plan and observed milestone history when execution is being evaluated. | Optional |
| Retrospection / Memory | Retrospection → Memory proposes a durable lesson with evidence. Memory → Retrospection returns an entry ID or an explicit provisional or rejected disposition. | Optional |
| Retrospection / Skills | Retrospection → Skills proposes a skill change with a source observation, desired behavior, and measurable improvement. Skills → Retrospection supplies evaluation outcomes for follow-up. | Optional |
| Retrospection / Verification | Verification → Retrospection provides target-scoped evidence and limits for diagnosing an outcome. Retrospection → Verification can submit a follow-up criterion against a later target. | Optional |
| Skills / Writing | Skills → Writing supplies skill prose, exact behavioral requirements, and protected literals. Writing → Skills returns the edited prose and flags wording that could change meaning. | Optional |
| Skills / Reviewing | Skills → Reviewing supplies a candidate skill, relevant criteria, and protected scope. Reviewing → Skills returns findings including trigger ambiguity or unclear instructions. | Optional |
| Skills / Verification | Skills → Verification supplies skill packaging and behavioral criteria with validator or evaluation evidence. Verification → Skills returns a result for the candidate package. | Optional |

## Shared formats

A format is defined once. Short handoffs may use prose with the same semantics. For structured handoffs, include only the needed format and reachable sources. At build time, ship required excerpts verbatim inside the package. Better Skills records their canonical source revisions and checks the packaged text in its build record. Design links do not become runtime links to siblings. Fields are required unless marked optional. IDs and references are nonempty strings. Use a stable `project_id` from project configuration or the task system across worktrees and agents. Reuse the task system’s `task_id`, or assign one and record it on the task surface. Qualify exported criterion and finding references with project and task context when applicable. Keep local IDs readable and stable while their meaning is unchanged.

Suite CLIs use `0` for success, `1` for invalid content or a missing requested record, `2` for an invocation that could not run or read its input, and `3` for a state conflict. Keep tool-specific payloads. A CLI with a `status` field uses `ok`, `invalid`, `unavailable`, or `conflict` accordingly.

### Required package excerpts

Use this list to check that each runtime rule has its required excerpt in the package. Include conditional excerpts when the package implements the named feature.

| Canonical section | Packages |
| --- | --- |
| [Saved state](#saved-state) | Alignment, Memory, Planning, Recovery, Verification |
| [Shared formats](#shared-formats), identity and CLI conventions | Agents, Memory, Planning, Recovery, Skills, Verification. Include the identity rules in the other packages that export scoped IDs. |
| [Active plan](#active-plan), including adopted criteria in [Verification request and result](#verification-request-and-result) | Planning |
| [Change target](#change-target) | Git, Verification, and any package that constructs a change target itself |
| [Review finding](#review-finding) | Reviewing |
| [Knowledge entry](#knowledge-entry) | Memory and Retrospection |
| [Canonical Verification contract](docs/better-verification.md#one-request-and-one-result) | Verification itself and every package that emits or consumes a structured Verification handoff |

### Verification request and result

Better Verification owns the [canonical request, result, and evidence formats](docs/better-verification.md#one-request-and-one-result). Use them for a claim about a target under named criteria. The request’s criteria can be produced by Alignment or taken directly from an authoritative source. For an integrated target, a worker result is prior evidence only after each applicable observation is tagged with its criterion ID. A different target requires an applicability judgment. An active plan, review finding, or recovery checkpoint can reference the result. Their own statuses still serve their distinct jobs.

An adopted criterion comes from the owner’s request, an applicable authoritative project requirement, or an owner-approved proposal. Record the source for every gate criterion. An agent can check exploratory criteria, but they cannot satisfy a gate before adoption.

### Active plan

Better Planning owns the plan. A structured plan has `task_id`, positive integer `revision`, `objective`, `requirements_ref`, `items`, and `gates`. Use the task system’s stable ID or assign one for a standalone plan. Put directly supplied criteria in a named section of the task record so `requirements_ref` is resolvable. Bump the revision after any edit to the plan. Item and gate IDs share one namespace and retain their meaning across revisions.

- Each item has `id`, `objective`, `deliverable`, `requires` (item or gate IDs), and `state` (`pending`, `active`, `blocked`, `done`, or `dropped`). Optional `result_ref` cites the artifact. Blocked items include a `note`. Dropped items require `decision_ref` and do not satisfy prerequisites. Revise affected dependencies. An approval item cites `decision_ref` when done.
- Each gate has `id`, `requires` (item or gate IDs), `scope`, `criterion_ids`, `state` (`pending`, `blocked`, or `passed`), and optional `target` and `result_ref`. A blocked gate includes a `note`. Resolve `target` against live state before requesting checks. A passed gate requires the target and a result reference showing every criterion for that gate passed. Only already adopted criterion IDs are allowed. A non-verification prerequisite, such as an approval, is a plan item completed by recording its authoritative decision reference. Material scope changes return to the owner.
- A runnable item has its prerequisites done or passed. Recheck an evidence gate’s target before relying on it. If prerequisites, criteria, or target invalidate the evidence, reopen the gate, clear its current result binding, pause affected active work, and reassess completed dependents. Preserve old bindings in the task system’s revision history, or the optional `history` array below. `closed` optionally records closure as a boolean. Every undropped item and remaining gate must be satisfied unless an optional `closure_ref` cites an explicit owner disposition.
- Each `history` object has `revision` (the positive integer plan revision recording the change), `id` (the item or gate ID), and `from` and `to` (states from that item's or gate's vocabulary). Use null `to` for a gate retired by waiver. Use `prior_target` and `prior_result_ref` when the change clears those bindings. Historical IDs may refer to a retired gate.

### Change target

Better Git owns the Git handoff. It has `repository_ref`, `workspace_ref`, full `base_revision`, and `target`. A clean target is `repo:<repository-id>@<full-candidate-revision>:clean`. A dirty target is `repo:<repository-id>@<full-candidate-revision>:snapshot:<view>:<tree-id>`, where `view` is `staged` or `worktree` and `tree-id` is the full Git tree ID. For dirty state, `artifact_ref` points to the tree and recorded scope. Use `sha256:<hex-digest>` for a single file outside Git or an immutable artifact revision for another non-Git target. [Better Git](docs/better-git.md#workflow-and-components) defines how to produce these IDs.

### Review finding

Better Reviewing owns a finding. It has `id`, `target`, `location`, `severity` (`blocking`, `major`, or `minor`), `observation`, `impact`, and `evidence_refs` (one or more). Optional `suggestion` describes a correction and optional `criterion_id` points to an adopted criterion. A confirmed failure of a required criterion in scope is blocking, as is a defect that makes progression unsafe. A major finding is a material defect with narrower impact. A minor finding is a local issue worth correcting. Keep the original finding and record disposition separately by ID. Prove a fix with a verification request on the repaired target.

### Knowledge entry

Better Memory owns the knowledge entry. A candidate has `statement`, `scope` (`global`, `project`, or `task`), `confidence` (`supported` or `provisional`), and one or more `source_refs`. Project and task scopes require `project_id`. Task scope also requires `task_id`. Other scope keys are omitted. Optional `applicability` records use conditions. Optional UTC `verified_at` records a documented evidence check, distinct from editing. Storage assigns `id`, positive integer `revision` starting at 1, UTC `created_at` and `updated_at`, and `state` (`active`, `provisional`, or `archived`). Only active entries appear by default. Archived entries have a `reason` and require explicit history access within authorized scope. Source references keep their own access controls. Execution state stays with the task.

## Loading

Choose the lead by the requested outcome. Add another skill only when its output is needed for a distinct part of the job. Load just the reference for the current situation. When a task is small, obvious, and reversible, use the single relevant skill if any. Keep one-check verification inline. Skip plans, delegation, checkpoints, retrospectives, and memory writes unless the work has the corresponding need.

| Request or decision | Lead and boundary |
| --- | --- |
| Clarify a consequential ambiguity | Alignment leads. If the requirements are already settled, start at the next applicable step. |
| Sequence dependent work or decide which planned phase can proceed | Planning leads. Load Recovery first when resuming a stopped run so the plan uses live state. Use Agents only when another agent’s work is genuinely needed. |
| Delegate, distribute context, or accept a worker result | Agents leads. Git handles actual repository isolation. Reviewing inspects for defects. Verification substantiates a verdict. |
| Recall or preserve a durable discovery | Memory leads. Recovery leads for execution progress. Retrospection leads when the goal is to explain why a completed run went wrong. |
| Write or revise prose | Writing leads on wording-only work, including skill prose. Skills leads when the task changes a package, trigger, or prescribed behavior, or evaluates skill discovery or behavior. Python leads on language-specific docstring rules. |
| Find defects or prove a fix | Reviewing leads when looking for defects. Verification leads when criteria and a target are already known and a verdict is requested. A proven defect can become a focused verification criterion after repair. |
| Code, restructure, or speed up | Python supplies conventions on Python tasks. Refactoring leads when the deliverable is a behavior-preserving structural change. Performance leads when the requested outcome is measured improvement. Use Refactoring within a measured optimization only where the transformation is a separable job. |
| Commit, isolate, preserve, or integrate repository work | Git leads on repository operations. It can receive an approved integration order or gate result, while responsibility for task progression stays with the acting agent. |

Use observable mid-task cues in the owning workflows and test their selective loading. Before an action that would be unsafe to repeat after a lost response, consider Recovery. Before accepting worker claims or reusing evidence after an edit or integration, consider Verification. A second evidence-backed contract interpretation calls for Alignment. A hard-won durable discovery calls for Memory. A repeated correction or a gate passed on the wrong evidence calls for Retrospection. Use Refactoring for a separable structural change with behavior at risk. Test trigger descriptions against neighboring leads and cases requiring no skill with the suite installed.

## Active workspace skills

The four entries below are in `.claude/skills/`. Absorb means carry forward useful behavior into the named suite owner and retire the duplicate after parity checks and approved migration. Keep project-specific sources where they belong. The suite has no runtime dependency on the old skills.

| Active skill | Disposition |
| --- | --- |
| `agent-orchestration` | **Absorb** brief, context, missing-workspace inputs, acceptance, and bounded corrections into Agents. Set `max_writers` to 3 for writing workers with the parent excluded from that count and included in overlap checks. Keep the rerun rules for parity. Use the least capable appropriate host-supported tier without portable model names. Git integrates in order and records each target; Verification owns evidence applicability. |
| `agent-skills` | **Absorb** portable packaging, reachable resource validation, trigger isolation, baseline evaluations, and migration checks into Skills. Keep host and project checks explicit. |
| `agent-retrospective` | **Replace** after parity on evidence, actionable proposals, and carried-forward findings. Keep the collector and validator until Better Retrospection is built, then decide whether to retain them. Keep routing to decision owners and use material execution signals for loading. |
| `python-standards` | **Absorb** portable guidance only. Keep the project skill, rules, and checker paths as the workspace authority. CI and Claude hook calls must be inventoried and updated if those paths ever move. Route project Python work there first. |

Before retiring overlap, establish parity on both intended hosts or obtain an explicit owner-approved narrower cutover. An unavailable host remains uncovered. Keep the incumbent disabled but restorable during a defined trial, and switch back on a material regression with authorization. Compare representative failure fixtures against work without the skill and record the outcome and time or cost. Use those results to size the build.

## Scenarios

These are design walkthroughs, not records of work performed. A skill can be skipped if its input is already available and its specialized workflow adds nothing. These versions deliberately exercise different handoffs across all 14 skills.

### 1. Edit one release-note sentence

The owner gives a sentence and asks for a shorter version that preserves the supported versions. **Writing** uses its core only, keeps the version range and qualifier intact, compares source and rewrite inline, and returns the sentence.

### 2. Resume a staged CSV migration after a dropped connection

The owner asks to retire a CSV column while keeping JSON callers compatible. **Alignment** records `CSV-1` for omitting that column from the staged CSV and `JSON-1` for retaining the JSON field in the candidate API. **Planning** orders the change and import with separate gates, requiring the JSON gate before the import. **Git** identifies the candidate workspace. **Verification** checks `JSON-1` on that exact candidate and the acting agent records the passed gate. Before issuing the import, **Recovery** saves the checkpoint and locator with the plan and JSON result references and the operation intent carrying the service correlation reference. The run stops before recording a response.

A new run loads **Recovery** first. It reads the locator, inspects the live candidate with **Git**, and queries **Memory** for staging import status by correlation, using the project and task IDs. The discovery identifies the status endpoint. The agent supplies the actual job correlation reference to the service and the current receipt confirms the import was applied. **Verification** checks `CSV-1` on the live staging import and reuses the candidate result for `JSON-1` if still applicable, or rechecks it against the current candidate. **Planning** records the observed import and applies each gate to its matching result before advancing the milestone. Recovery references the reconciled plan and closes the checkpoint. The import runs once.

### 3. Reduce Python export time with a comparable benchmark

The owner asks to reduce export wall time by at least 20% without changing output ordering. **Performance** proposes the representative workload and the median paired reduction as the metric. **Alignment** records the agreed conditions, threshold, and ordering criterion. Performance profiles the baseline and identifies repeated normalization. **Python** supplies applicable conventions. **Refactoring** consolidates the duplicate path within the ordering boundary and returns the changed surface and ordering observations for the exact candidate. Performance returns the benchmark observations for that same candidate. **Verification** assesses both criteria from those observations and reruns checks only for gaps or inapplicable evidence.

### 4. Integrate two independent Python changes

The owner requests a null-safe parser and independent retry logging. The task records `PARSE-1` and `LOG-1`. **Planning** records two work items, an integration item requiring both accepted artifacts, and a gate requiring the combined target and both criteria. **Agents** confirms separate write scopes. **Git** provides worktrees on one baseline. Agents binds each workspace, criterion, and plan item ID to its brief. Workers apply **Python** conventions and submit results. **Reviewing** finds a null-input failure. Agents confirms the parser worker stopped, preserves its diff, and returns its reserved assignment to `pending` for checked redispatch. **Verification** checks each candidate and Agents accepts each against its brief. **Git** returns the combined target from the integration item. Verification checks both criteria there. The acting agent applies the gate only to that matching result.

### 5. Improve a skill after a recurring missed gate

The owner asks to investigate why two sessions called worker-local tests an integration pass. **Retrospection** compares plan history and verification results, identifies that the acting agent accepted a valid worker result at a different plan gate, proposes tightening Better Planning’s instructions, and submits the supported lesson to **Memory**. **Skills** reproduces the failure against the existing instructions, then packages the approved change. **Writing** edits the instruction while preserving its requirements. **Reviewing** checks the changed instruction and any affected trigger for defects. Skills evaluates the candidate with a valid worker-local pass that must leave the gate blocked, and a matching combined-target pass that must allow it to advance. Skills sends the candidate and those observations to **Verification** for the package verdict. Retrospection records the improvement demonstrated by the before/after comparison.

## Build order

1. **Better Verification, Better Alignment, Better Recovery.** Build and test the shared verdict first, then the criteria and single-run handoff flows that consume it. Each can be used on its own.
2. **Better Planning, Better Git, Better Agents.** Establish gate application and repository target identity before testing worker delegation against both. Keep the serial fallback available.
3. **Better Memory, Better Writing, Better Python.** Build durable knowledge, prose, and Python standards before the consumers that depend on their outputs in suite tests.
4. **Better Reviewing, Better Refactoring, Better Performance.** Use the existing target, evidence, and language conventions to exercise defect findings, preserved behavior, and measured improvements.
5. **Better Retrospection, Better Skills.** Use real run records to evaluate improvements and migrate the workspace skills once the relevant suite behavior has parity.

This is an integration and evaluation order. All runtime skill relationships remain optional.
