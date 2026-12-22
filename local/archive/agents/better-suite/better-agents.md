# Better Agents

## Overview

A project- and programming-language-agnostic skill that improves how AI agents delegate work, coordinate subagents, distribute context, manage resources, and account for delegated results.

The goal is to use subagents when their independent work, specialist capabilities, or fresh perspective can improve an outcome or reduce execution time. Delegation should not become a default response to task complexity. Every worker should have a clearly bounded assignment, an identifiable parent, an appropriate context and resource budget, and a verifiable deliverable.

Better Agents owns delegation, task isolation requirements, context distribution, resource allocation, and acceptance of delegated results. It is an execution skill, not a persistence system. It does not own the overall implementation plan, normal task progression, Git operations, persistent memory, durable execution state, execution recovery, or final task verification.

## Design Principles

- **Selective delegation:** Delegate only when there is a reasonable benefit relative to communication, context, coordination, and integration costs. Direct execution remains a valid default.
- **One accountable parent:** Every worker assignment has one coordinating parent responsible for its scope, dependencies, deliverable, and integration request.
- **Bounded assignments:** Define what the worker must accomplish, what it may change, what it must preserve, and when it must stop or escalate.
- **Independent execution:** Parallel workers should not compete for ownership of the same mutable resources. Read-only workers require less isolation than workers who make changes.
- **Context on demand:** Supply the minimum complete context needed for a worker's task; avoid transferring an entire parent conversation automatically.
- **Bounded resource use:** Define applicable limits for concurrency, delegation depth, time, token use, tool calls, and retries. Distinguish estimates from observed consumption.
- **Evidence over self-report:** A worker's completion message is a claim. Acceptance requires the expected deliverable and appropriate evidence.
- **Hierarchical integration:** Worker outputs return to their parent for review and coordination before the combined result proceeds upward.
- **No independent persistence:** Maintain assignment and result contracts only as temporary execution data in the active agent context or host-provided task state. Pass any information needed across sessions to Better Recovery through the existing checkpoint workflow.
- **Executor separation:** Validate supplied assignments, dependencies, overlap, budgets, and result contracts through reusable scripts. Keep semantic decisions with the coordinating agent and policy exceptions with the owner.
- **Host capabilities:** Respect the agent environment's actual tools, permissions, and delegation policy. Do not claim to have spawned, monitored, isolated, or stopped a worker without evidence from the host.

## Directory Structure

The proposed skill can be installed in a personal agent environment such as Claude Code. The core references and scripts should remain portable, with host-specific integration isolated behind adapters.

```text
better-agents/
├── SKILL.md
├── scripts/
│   ├── agents.py
│   ├── assignments.py
│   ├── dependencies.py
│   ├── budgets.py
│   ├── results.py
│   ├── validate.py
│   └── tests/
└── references/
    ├── delegation-standard.md
    ├── assignment-schema.md
    ├── context-contract.md
    ├── isolation-standard.md
    ├── resource-policy.md
    ├── coordination-workflow.md
    └── result-standard.md
```

Better Agents requires no persistent working directory, assignment database, usage ledger, or result archive outside its skill definition. Structured assignment and result contracts are exchanged through the active agent context, host-provided task mechanisms, or machine-readable script inputs and outputs. Temporary files may be used only when necessary for an operation and are not a storage contract.

Better Workflow consumes assignment progress and results during normal execution. When interruption recovery is required, Better Recovery persists only the necessary assignment descriptions, observed worker IDs, statuses, resource information, and artifact references in its existing recovery records. It must not depend on references to ephemeral data that will be lost on interruption.

Better Retrospection receives available delegation outcomes and usage information through the host's telemetry or the workflow's reports. Better Agents does not maintain historical metrics independently.

## Agent Hierarchy

Delegation follows the hierarchy of the work rather than creating an unrestricted group of independent workers.

```text
Task: authentication-upgrade
└── Parent agent
    ├── Worker A: data model implementation
    ├── Worker B: service implementation
    │   └── Worker B1: read-only investigation (if authorized)
    └── Worker C: independent review
```

The parent agent is responsible for the combined outcome within its assigned scope. A worker may become a parent only if nested delegation is permitted and its available resources, authority, and dependencies allow it.

Every child inherits its parent's applicable constraints. A child may receive narrower permissions, but may not expand authority, grant approvals, change project policy, or escape the parent's resource limits.

Results are returned to the immediate parent. A parent with multiple children coordinates their outputs, validates compatibility, and returns its combined result upward. Better Workflow leads overall task progression, while Better Verification owns the final task-level verification verdict.

### Repository Isolation

For coding assignments, request repository isolation through Better Git:

- Independent implementation tasks use an authorized task branch.
- Concurrently editing workers receive branches based on explicitly identified parent commits and dedicated worktrees.
- Worker branches integrate into their immediate parent's authorized branch; workers do not merge directly into the main branch.
- Read-only investigation or review does not require a new branch by default.
- Overlapping write scopes must be resolved before concurrent execution or converted into sequential work.
- Dependent workers receive a verified upstream baseline or wait until the dependency becomes available.

Better Agents identifies the need for isolation, declares worker boundaries, and coordinates the integration request. Better Git owns branch/worktree creation, commit and merge operations, conflict workflows, and cleanup. Branch naming should follow Better Git's conventions rather than duplicate them here.

For non-Git tasks, request an appropriate isolated workspace, copy, document scope, or other supported mechanism from the artifact owner. Ownership labels are not security enforcement; if actual isolation is unavailable, do not run conflicting write operations in parallel.

## Assignment Contract

Every delegated task has an individually identifiable assignment tied to a stable task ID supplied by the task or execution system.

Better Agents defines assignment IDs and parent-child relationships for the active delegation cycle; it consumes existing identifiers from the host or recovered task state when available. Better Planning owns the overall plan and dependencies between its work items. An assignment references a plan item rather than becoming a competing implementation plan.

### Example

```yaml
schema_version: 1
assignment_id: worker-002
task_id: task-017
parent_assignment_id: root
plan_item_ref: plan-017/implement-models
role: implementation
objective: Implement the data model changes defined by the plan.
status: assigned
scope:
  mode: write
  allowed_paths:
    - src/models/
  excluded_paths:
    - src/services/
dependencies: []
context:
  requirements_ref: requirements-017@v1
  plan_ref: plan-017@v2
  context_manifest_ref: context-002
workspace_ref: git-worktree-002
budget:
  max_tokens: 40000
  max_attempts: 2
  max_child_agents: 0
deliverables:
  - implementation_ref
  - verification_refs
  - result_summary
approval_refs: []
```

The example is illustrative. Its budget, paths, references, and supported constraints would be established by the parent for the actual task. A token limit must not be represented as enforced unless the host offers a corresponding control.

### Assignment Requirements

| Field | Responsibility |
| --- | --- |
| Assignment, task, and parent IDs | Identify ownership, ancestry, and the originating task. |
| Plan item or requested work reference | Tie delegated work to the approved plan or directly authorized objective. |
| Objective and role | Describe the result the worker is responsible for producing. |
| Scope and access mode | Define permitted reads and writes, exclusions, and resources controlled by other workers. |
| Dependencies | Reference prerequisite assignments or externally supplied evidence. |
| Context references | Identify the selected requirements, standards, artifacts, and applicable memories. |
| Workspace reference | Identify the supported isolation arrangement, when necessary. |
| Resource budget | Describe permitted effort and which limits are actually enforceable. |
| Deliverables and acceptance checks | Define expected artifacts, evidence, format, and worker-specific acceptance criteria. |
| Permissions and escalation | Identify approval gates, nested delegation restrictions, and conditions for stopping. |
| Status | Record the observed assignment lifecycle, not the overall task status. |

Assignments can use roles such as investigation, implementation, review, or verification. These are responsibilities for a particular assignment, not permanent model personalities. Select roles, models, and tools according to host capabilities, task complexity, budget, and owner authorization.

Do not give a worker an unrelated directory, the entire conversation, or broad authority simply because it has an important role.

## Delegation Decision

Before creating workers, compare direct execution, sequential delegation, and parallel delegation.

| Situation | Preferred approach |
| --- | --- |
| Small, straightforward task with low uncertainty | Parent executes directly. |
| Independent, read-only investigations | Parallel delegation where useful and authorized. |
| Independent implementation slices with distinct write scopes | Parallel workers with suitable isolation. |
| Implementation slices that depend on one another's outputs | Sequential execution or dependency-aware dispatch. |
| Work requiring frequent shared-file changes | One editing agent, or explicit serialized ownership. |
| Complex implementation requiring independent critique | Separate reviewer after the relevant artifact exists. |
| Unclear owner requirements or unresolved high-impact decisions | Resolve through Better Alignment before delegating affected work. |
| Missing delegation capability, budget, or permission | Perform directly if appropriate, or report the limitation. |

Use delegation only for bounded work that benefits from a separate execution context. Do not spawn a worker merely to read a file, execute a deterministic script, or duplicate an existing investigation when the parent can obtain the result more reliably.

### Parallelism and Dependencies

The parent translates approved plan items into narrowly scoped worker assignments. Better Agents owns the dispatch dependencies between those assignments; it does not revise the plan's dependency structure without involving Better Planning.

Before dispatch, deterministic checks should identify:

- Duplicate assignment IDs and missing dependency references.
- Cycles in the assignment dependency graph.
- Workers waiting on incomplete prerequisites.
- Declared write-scope overlaps, including directory prefixes and shared generated outputs.
- Concurrency, delegation depth, and resource-limit violations.

These checks cannot prove that two changes are semantically compatible. Indirect dependencies, interface changes, or undocumented write effects require agent judgment and subsequent integration verification.

## Skill Workflow

Better Agents has four primary workflows: delegation design, worker provisioning and dispatch, active coordination, and result acceptance.

### 1. Designing Delegation

| Step | Executor | Action |
| --- | --- | --- |
| Establish the task | Agent | Load approved requirements, plan items, and relevant policy from the responsible skills. |
| Evaluate delegation | Agent | Decide whether direct execution, sequential workers, parallel workers, or independent review is justified. |
| Define assignments | Agent | Create bounded objectives, roles, dependencies, write scopes, deliverables, acceptance checks, and escalation rules. |
| Allocate resources | Agent / Code | Propose budgets and calculate whether reservations and concurrency fit parent and owner limits. |
| Validate topology | Code | Check identifiers, ancestry, dependencies, overlap candidates, and limits. |
| Resolve exceptions | Agent / Owner | Clarify ambiguity, revise conflicting assignments, or obtain required authorization. |

The workflow may conclude that no subagent is needed. This is a successful delegation decision.

### 2. Provisioning and Dispatching Workers

| Step | Executor | Action |
| --- | --- | --- |
| Prepare context contract | Agent | Specify the information the worker needs and ask Better Context to assemble the relevant context. |
| Provision isolation | Agent / Code | Request an authorized workspace through Better Git or the appropriate artifact owner. |
| Validate readiness | Code | Verify assignment inputs, prerequisite status, workspace references, permission and budget constraints. |
| Dispatch | Code / Agent | Use the supported host delegation capability to create the worker with its assignment. |
| Return observed state | Code | Return the host-reported worker identifier, assignment status, and applicable limits to the coordinating parent. |
| Supply recovery inputs | Agent / Code | Pass the pertinent assignment contract, observed worker state, and artifact references through the workflow's existing checkpoint interface when required. Better Recovery owns persistence. |

Do not assume a requested worker exists until the host confirms it. If provisioning or dispatch fails, preserve the observed state and resolve it before creating a replacement.

### 3. Coordinating Active Workers

| Step | Executor | Action |
| --- | --- | --- |
| Observe progress | Code | Read available host-reported statuses, results, and resource usage. |
| Evaluate dependencies | Code | Identify workers ready to run, blocked assignments, and budget threshold candidates. |
| Coordinate changes | Agent | Address blockers, communicate relevant upstream changes, and prevent conflicting or duplicated work. |
| Handle uncertainty | Agent | Ask for missing evidence, or invoke Better Alignment and Better Planning if the issue exceeds the assignment scope. |
| Manage resources | Agent / Code | Compare observed usage against limits and estimates, decide whether to narrow, pause, terminate, or request an approved extension. |
| Manage interruption | Agent / Code | Preserve completed results, report active or unknown worker states to Better Recovery, and request authorized cancellation or reassignment when appropriate. |
| Escalate if needed | Owner | Resolve permission exceptions, material scope changes, resource overruns requiring approval, or decisions reserved to the owner. |

Use status events or reasonable polling intervals; avoid repeatedly consuming model context on unchanged status. A worker should not silently expand its assignment or launch nested workers without authorization.

### 4. Accepting and Integrating Results

| Step | Executor | Action |
| --- | --- | --- |
| Collect result | Code | Read the worker's returned result and associated artifact references, evidence, and usage data from the host or caller. |
| Check the contract | Code | Validate required fields, assignment identity, expected artifact types, and available declared-scope checks. |
| Review the result | Agent | Assess whether the output satisfies the delegated objective, respects the scope, and addresses its acceptance checks. |
| Validate evidence | Agent / Code | Request Better Verification to reproduce or assess checks where needed. Preserve unverified claims and limitations explicitly. |
| Resolve findings | Agent | Accept, request a bounded correction, reject, or escalate. Do not endlessly retry failed work. |
| Coordinate integration | Agent / Code | For editing assignments, request Better Git or the relevant artifact owner to integrate accepted outputs according to the dependency order. |
| Verify combinations | Agent / Code | Request integration checks from Better Verification. Worker-local success does not establish combined correctness. |
| Return results | Agent / Code | Supply Better Workflow with accepted deliverables, integration references, unresolved issues, usage, and assignment dispositions. |

Acceptance is specific to a delegated assignment. Better Workflow retains authority over normal task progression, and Better Verification owns the final task-level verification verdict.

## Result Contract

Every worker returns a concise, structured result. It must identify what was done and what remains uncertain, rather than simply assert completion.

```yaml
assignment_id: worker-002
status: submitted
summary: Implemented the requested data model changes.
artifacts:
  - type: commit
    ref: example-commit-reference
verification:
  - check: relevant-model-tests
    outcome: passed
    evidence_ref: verification-002
limitations:
  - Integration tests have not been run.
blockers: []
scope_exceptions: []
usage:
  source: host-telemetry
  input_tokens: 18000
  output_tokens: 4000
```

All values are illustrative. Unknown accounting fields must remain unknown, not zero. Evidence references must be resolvable in the authorized environment. The worker should report incomplete work and deviations, even if its assigned budget or execution time has been exhausted.

### Result Dispositions

| Disposition | Meaning |
| --- | --- |
| Submitted | The worker supplied a result; the parent has not accepted it. |
| Accepted | The parent determined that the delegated deliverable meets its contract with adequate evidence. |
| Correction requested | A specific deficiency remains; a bounded corrective attempt is authorized. |
| Blocked | Progress requires a dependency, evidence, authorization, or owner decision. |
| Rejected | The result cannot be safely accepted as delivered. Preserve relevant evidence and artifacts. |
| Cancelled / failed / unknown | Host-reported outcome or unresolved worker state; inspect preserved work before replacement. |

The result disposition does not imply whether the overall task is complete or whether a branch has been integrated. Integration status should reference evidence from the responsible owner.

## Resource Management

Better Agents owns resource allocation for workers within the limits provided by the owner and active workflow. Better Context owns the selection and assembly of worker context. Better Retrospection owns post-task analysis of recurring inefficiencies.

Resource policy may include:

- Maximum concurrent workers and nesting depth.
- Per-assignment and aggregate token or time budgets.
- Maximum attempts or corrective cycles.
- Tool or capability restrictions.
- Model selection policy when the host supports selectable models.
- Stop thresholds and approval requirements for budget increases.

Reserve parent capacity for coordination, review, and integration. Nested workers must use a share of their parent's allocation rather than create independent, unlimited budgets.

| Metric | Measurement |
| --- | --- |
| Input and output tokens | Use actual host telemetry when exposed; separate billed or cached categories when available. |
| Elapsed time | Record observed start and finish times with clear clock and unit conventions. |
| Worker utilization | Track available status durations and completed assignments. |
| Corrective attempts | Count actual redispatches or correction cycles. |
| Coordination and integration cost | Record parent overhead and relevant integration work separately from worker effort when measurable. |
| Planned versus actual consumption | Compare estimates to measured values using consistent units; avoid double-counting descendant usage. |

Hard enforcement depends on the host. When limits cannot be enforced, report them as advisory and monitor available telemetry. An absent metric is unknown. Do not extrapolate missing information into precise actual consumption.

## Failure and Interruption Handling

Common cases include invalid assignments, unavailable tools, worker timeouts, conflicting edits, missing deliverables, exhausted budgets, and interrupted host sessions.

Better Agents owns assignment-level coordination: blocking dependent workers, requesting a correction, cancelling when authorized, or deciding whether an assignment needs reassignment.

Better Recovery owns reconstructing interrupted execution and preserving durable checkpoints. Supply the necessary assignment data, observed worker identifiers, statuses, artifact references, and uncertain operations; do not maintain an independent run store. Better Git owns any necessary worktree or branch recovery.

Do not launch a replacement worker against the same writable resources until the original worker's status and ownership are resolved. A cancellation request is not proof that a worker stopped. Ask the responsible artifact owner or Better Recovery to preserve unsuccessful outputs when useful and authorized; cleanup follows that system's preservation policy.

## Component Responsibilities

### SKILL.md

Define invocation conditions, delegation decisions, applicable reference loading, parent-child responsibilities, worker provisioning, coordination, result acceptance, and escalation. Route deterministic checks through scripts and specialized operations through their owning skills.

### Scripts

| Script | Responsibility |
| --- | --- |
| agents.py | CLI entry point for assignment validation, readiness, status, budget reporting, and result checks. |
| assignments.py | Validate and construct assignment contracts, identifiers, parent relationships, and supplied lifecycle observations. |
| dependencies.py | Validate the dispatch graph, eligibility, cycles, and declared scope overlap. |
| budgets.py | Calculate reservations and aggregate supplied usage, check thresholds, compare estimates with actuals, and prevent double counting. |
| results.py | Validate result contracts, artifact references, dispositions, and integration references. |
| validate.py | Schema, task identity, ancestry, authorization policy, scope, and reference validation. |
| scripts/tests/ | Regression tests covering duplicate IDs, dependency cycles, conflicting paths, budget nesting, unknown telemetry, incomplete results, and invalid transitions. |

Use machine-readable input and output, declared runtime dependencies, and safe paths. Deterministic checks accept the assignment graph, budget allocations, observations, and result contracts from the caller and return findings without persisting execution state. Host-specific dispatch and monitoring may be implemented through supported adapters. The coordinating parent manages live allocation and reservations using the host's available state; Better Workflow receives progress summaries and Better Recovery persists recovery inputs when required. The scripts must not claim to control host capabilities they do not possess or independently implement Git, recovery, or verification workflows.

### References

| Reference | Responsibility |
| --- | --- |
| delegation-standard.md | Delegation decisions, roles, hierarchy, autonomy, and escalation. |
| assignment-schema.md | Required assignment fields, ownership, lifecycle, and worker contracts. |
| context-contract.md | Required worker context inputs and interface to Better Context. |
| isolation-standard.md | Scope boundaries, read/write classification, and interface to Better Git or artifact isolation. |
| resource-policy.md | Budget allocation, nested reservations, concurrency, limits, and usage reporting. |
| coordination-workflow.md | Dependency-aware dispatch, active monitoring, changes, and failure handling. |
| result-standard.md | Worker result format, acceptance, corrections, and integration gates. |

## Integration With Better Skills

| Skill | Authoritative responsibility | Interaction with Better Agents |
| --- | --- | --- |
| Better Alignment | Owner intent, requirements, and approval boundaries. | Resolves ambiguity and material scope changes. |
| Better Planning | Work breakdown, dependencies, and plan. | Supplies work items and revises the plan if boundaries change. |
| Better Workflow | Active task sequencing and overall progression. | Requests delegation and consumes assignment progress and results. |
| Better Context | Context selection, assembly, and budgeting. | Prepares worker context from the assignment contract and its allocation. |
| Better Memory | Persistent learned knowledge. | Supplies relevant memories via Better Context; retains useful discoveries through its own workflow. |
| Better Git | Repository isolation, operations, and integration. | Provisions worker branches/worktrees and integrates accepted changes. |
| Better Reviewing | Evidence-backed artifact review. | Provides review findings, including from independent review workers. |
| Better Verification | Validation of worker and task outcomes. | Supplies evidence for delegated acceptance and integrated verification. |
| Better Recovery | Durable execution state, checkpoints, and resumption. | Receives necessary assignment/result data, workspace references, and observed status for recovery; supplies reconstructed state back when needed. |
| Better Retrospection | Post-task analysis and systemic improvement proposals. | Consumes available host telemetry and returned delegation outcomes and resource summaries to evaluate efficiency. |

Better Agents may delegate the execution of another skill to a worker when authorized. This does not transfer ownership of that skill's standards or authoritative outputs.

## Completion Criteria

A delegation cycle is complete when:

- Delegation is justified, authorized, and bounded by explicit assignment contracts.
- Every worker has one accountable parent, appropriate context, and suitable isolation.
- Dependencies and declared write ownership were checked before conflicting operations could run.
- Resource usage has been reported as measured or explicitly unknown; limits and exceptions are documented.
- Every assignment has an evidence-backed outcome or explicitly unresolved status.
- Accepted deliverables have been handed back to the immediate parent and required integration has been coordinated.
- Better Verification has supplied relevant checks, or the limits of available verification are reported.
- Interrupted or failed work has been preserved or handed to Better Recovery as appropriate.
- Better Workflow has received the results, outstanding issues, and integration references. Any required durable recovery information has been handed to Better Recovery rather than saved by this skill.

The overall implementation task remains subject to its own acceptance and completion gates.

## Implementation Roadmap

1. Define delegation policy, assignment and result schemas, roles, authority, and collaboration contracts.
2. Implement deterministic assignment validation, dependency checks, declared scope overlap checks, and resource accounting with tests.
3. Integrate supported host delegation and monitoring capabilities, initially with read-only workers.
4. Add isolated editing assignments, dependency-aware integration through Better Git, correction handling, and worker acceptance through Better Verification.
5. Add nested delegation, structured recovery inputs and outputs, and budget aggregation where the host and owner permit them.
6. Evaluate direct execution against delegated execution on representative tasks. Compare correctness, rework, wall time, resource consumption, integration overhead, and owner interventions before expanding delegation policies.

## Expected Outcome

A coordinated, accountable subagent system that delegates work selectively, preserves clear ownership, limits resource use, and returns verifiable results through the parent-child execution hierarchy. The skill improves how agents work together without duplicating planning, context management, Git, memory, recovery, or verification responsibilities.
