# Better Skill Suite Catalog

Better Skill Suite is a collection of installable skills for coding agents across projects, with Claude and Codex as the initial targets. Each skill owns a distinct job and works on its own. The [ownership map](MAP.md) records the design priorities, existing skill coverage, and current relationships.

## Design principles

- **Single owner.** Give each responsibility, standard, and authoritative state record one owner. The owner of the task retains approval authority.
- **Standalone use.** Use existing project sources and tools when related skills are absent. Label host-specific capabilities and provide a fallback.
- **Executor separation.** The owner makes reserved decisions. The agent applies judgment. Code performs repeatable mechanical work and reports failures.
- **Selective loading.** Load only the relevant references. Give each script or reference a specific point of use.
- **Portability.** Keep project rules and facts in their authoritative project sources. Declare required tools and permissions.
- **Evidence.** Define success checks and use observed results to assess what each skill improves.

## Skill catalog

### Agentic

#### Better Skills

`better-skills` · **Packaged, not evaluated.** See the [skill package](skills/better-skills/SKILL.md) and [build record](BUILD-RECORD.md). Evaluate against a case where a second host or repository exposes a lifecycle or validation gap the existing skill cannot cover with a small change.

Improves skill discovery, creation, organization, validation, maintenance, and deterministic script extraction.

- **Owns:** The skill lifecycle, skill structure standards, dependency boundaries, and skill-level evaluations.
- **Does not own:** Identifying execution failures or autonomously changing owner-approved policies.

#### Better Alignment

`better-alignment` · **Packaged, not evaluated.** See the [skill package](skills/better-alignment/SKILL.md) and [build record](BUILD-RECORD.md).

Turns owner intent into actionable requirements, constraints, and acceptance criteria.

Owns interpretation, recorded assumptions, and the record of agreed or outstanding decisions. The owner makes decisions reserved to them. Planning and evidence-based verification are separate jobs.

#### Better Planning

`better-planning` · **Packaged, not evaluated.** See the [skill package](skills/better-planning/SKILL.md) and [build record](BUILD-RECORD.md).

Owns work breakdown, dependencies, milestones, gate conditions, and milestone status within the active plan. The acting agent applies gates using the plan or the host’s task tracker. Owner intent, assignment of workers, repository operations, and verification verdicts have their own authorities.

#### Better Agents

`better-agents` · **Packaged, not evaluated.** See the [skill package](skills/better-agents/SKILL.md) and [build record](BUILD-RECORD.md).

Owns delegation decisions, worker assignments, context selection and refresh for briefs, worker resource allocations, return contracts, and acceptance of worker deliverables. Routine context selection stays with the acting agent. Task planning, repository operations, and final task verification have their own authorities.

#### Better Memory

`better-memory` · **Packaged, not evaluated.** See the [skill package](skills/better-memory/SKILL.md) and [build record](BUILD-RECORD.md). Evaluate against a case where repeated cross-session corrections show that available storage cannot retrieve the right advice with scope and provenance.

Improves persistent knowledge through selection, capture, storage, retrieval, consolidation, and removal of outdated information.

- **Owns:** Individually addressable memories, global/project/task scopes, provenance, knowledge indexing, retrieval, confidence, and maintenance.
- **Does not own:** Execution progress, checkpoints, task resumption, or the final decision about which information enters active context.

#### Better Recovery

`better-recovery` · **Packaged, not evaluated.** See the [skill package](skills/better-recovery/SKILL.md) and [build record](BUILD-RECORD.md).

Codex and Claude passed the [interruption screen](evaluations/better-recovery/results.md) using the existing workflow and `progress.md`.

Owns durable execution state, checkpoints, handoff records, interruption reconciliation, and safe task resumption. It preserves references to requirements, plans, and verification results. Durable learned knowledge and repository-specific operations have their own authorities.

#### Better Retrospection

`better-retrospection` · **Packaged, not evaluated.** See the [skill package](skills/better-retrospection/SKILL.md) and [build record](BUILD-RECORD.md). Evaluate against a case where several substantial sessions surface the same measurable failure and the existing workflow cannot track the improvement across hosts.

Evaluates completed agent work, identifies recurring failures and inefficiencies, and proposes evidence-based improvements to future workflows.

Rather than summarize a session, it investigates what happened, why it happened, and what should change.

- **Owns:** Retrospective evidence collection, metric analysis, failure classification, root-cause investigation, and improvement proposals.
- **Does not own:** Implementing changes to skills, modifying owner-approved rules, or directly managing persistent memory.

### General

#### Better Writing

`better-writing` · **Packaged, not evaluated.** See the [skill package](skills/better-writing/SKILL.md) and [build record](BUILD-RECORD.md). Evaluate against a case where workspace drafts show recurring, correctable prose failures that the current instructions miss and an editorial pass demonstrably catches.

Improves written output through shared prose standards, technical and conversational guidance, and editorial workflows.

- **Owns:** Prose clarity, accuracy of expression, concision, register, punctuation, and elimination of unnecessary filler and AI writing habits.
- **Does not own:** Determining factual content independently or defining the required anatomy of specialized artifacts.

#### Better Reviewing

`better-reviewing` · **Packaged, not evaluated.** See the [skill package](skills/better-reviewing/SKILL.md) and [build record](BUILD-RECORD.md). Evaluate against a case where artifact reviews repeatedly miss consequential defects or produce unusable findings across domains despite clear project standards.

Improves the review of code, documents, proposals, and other artifacts through defect identification and actionable feedback.

- **Owns:** Reviewing artifacts against requirements and applicable standards, identifying defects, assessing severity, and reporting evidence-backed findings.
- **Does not own:** Implementing fixes, defining specialized coding standards, or certifying overall task completion.

#### Better Verification

`better-verification` · **Packaged, not evaluated.** See the [skill package](skills/better-verification/SKILL.md) and [build record](BUILD-RECORD.md).

Owns check selection, criterion-to-evidence traceability, evidence applicability, and scoped verdicts. It checks approved criteria using available observations and specialist check results. The acting agent applies the verdict to progression. See the [shared request and result](docs/better-verification.md#one-request-and-one-result).

### Coding

#### Better Python

`better-python` · **Packaged, not evaluated.** See the [skill package](skills/better-python/SKILL.md) and [build record](BUILD-RECORD.md). Evaluate against a case where a second Python project shares concrete conventions or checkers that native tooling does not already express.

Applies portable Python conventions, compatibility and typing guidance, and scoped checks. A project Python skill leads wherever one covers the work.

- **Owns:** Reusable Python-specific design and implementation conventions, language-specific linting, formatting, and static checks.
- **Does not own:** Project architecture, Git operations, general refactoring workflows, or final task verification.

#### Better Git

`better-git` · **Packaged, not evaluated.** See the [skill package](skills/better-git/SKILL.md) and [build record](BUILD-RECORD.md). Evaluate against a case where concurrent writers or interrupted dirty worktrees become routine enough to test a reusable preservation and integration procedure.

Manages Git branches, worktrees, commits, integration, and authorized fetch and push operations. Pull-request creation belongs to the host workflow.

When work needs isolation, use the appropriate branch or worktree within the caller’s permissions. For concurrent writers, derive worktrees and branches from the agreed baseline and integrate verified changes in dependency order.

- **Owns:** Branch and worktree provisioning, naming, commit conventions, merge strategy, repository hygiene, conflict resolution workflows, and Git-specific recovery operations.
- **Does not own:** Task decomposition, delegation decisions, application-level recovery state, or functional acceptance testing.

#### Better Refactoring

`better-refactoring` · **Packaged, not evaluated.** See the [skill package](skills/better-refactoring/SKILL.md) and [build record](BUILD-RECORD.md). Evaluate against a case where repeated refactors across modules or languages need a reusable preserve-and-transform method beyond project checks.

Improves the internal structure of existing software while preserving its intended observable behavior.

- **Owns:** Refactoring strategy, safe incremental transformations, removal of duplication, dependency simplification, and explicit behavior-preservation boundaries.
- **Does not own:** Introducing new features, changing public contracts without authorization, or pursuing performance changes without a defined objective.

#### Better Performance

`better-performance` · **Packaged, not evaluated.** See the [skill package](skills/better-performance/SKILL.md) and [build record](BUILD-RECORD.md). Evaluate against a case where there is a recurring performance target, a representative workload, and at least one comparable baseline.

Improves software efficiency through measurement, diagnosis, targeted optimization, and benchmark comparison.

- **Owns:** Measurement methodology for agreed performance objectives, profiling, bottleneck identification, optimization strategy, and before-and-after performance analysis.
- **Does not own:** Agent token budgeting, speculative optimization, unrelated refactoring, or waiving functional correctness requirements.

## Evaluation queue

Screen these cases using the [evaluation rules](EVALUATION.md). The original design priorities are recorded in the map.

| Skill | Evidence from project work |
| --- | --- |
| Better Recovery | An interrupted namespace migration left two tasks stale at `running`. The successor reconciled the handoff against Git. [Continuation record](../claude/branches/__completed__/namespace-resources/prompt-continued.md#progress-file-the-handoff) |
| Better Agents | The orchestrator used parallel worktrees despite a serial, single-tree brief, leaving two uncommitted worker changes for a successor. [Deviation record](../claude/branches/__completed__/namespace-resources/progress.md#deviation-from-the-brief-and-how-it-was-handled) |
| Better Planning | An accepted decision to make the image helpers private was never assigned to a phase and was missing at publication review. [Publication review](../claude/branches/__completed__/code-placement/review.md#1-apply-the-decision-to-make-the-image-helpers-private) |
| Better Alignment | A requirement that all checkers exit zero contradicted the owner's decision that the import checker should report findings with exit one. [Independent phase review](../claude/branches/agent-infrastructure/progress.md#independent-review-of-phase-1) |
| Better Git | Worktree removal failed after Git deregistered two worktrees, leaving orphan directories. [Namespace migration close](../claude/branches/__completed__/namespace-resources/progress.md#session-4-close--the-upgrade-is-complete) |
| Better Skills | A skill shipped with a broken template link that failed the strict package checker. [Memory and retrospection audit](../claude/proposals/memory-and-retrospection/notes.md#the-broken-template-reference) |
| Better Retrospection | The earlier workflow wrote reports without reading them or carrying unresolved findings into the next retrospective. [Retrospective finding R-01](../../.claude/memory/retrospectives/code-standardization.md#findings-and-root-causes) |
| Better Memory | Three open findings were discoverable only by opening the original report. [Memory audit](../claude/proposals/memory-and-retrospection/notes.md#open-findings-nothing-surfaces) |
| Better Refactoring | A test cleanup moved expressions outside assertions and changed behavior under `python -O`, although the tests passed independently. [Shared-models integration record](../claude/branches/__completed__/code-standardization/progress.md#phase-5c-shared-models) |
| Better Python | HTTP transport integration failed mypy because a URL typed as `HttpUrl` received a `str` and did not match the client argument type. [HTTP transport record](../claude/branches/__completed__/code-standardization/progress.md#phase-6b-http-transport) |
| Better Performance | A refactor doubled paid expansion requests while the result checks stayed green. A request-count check reproduced four requests where two were expected. [Namespace migration lesson](../claude/branches/__completed__/namespace-resources/progress.md#the-lesson-worth-carrying-out-of-this-upgrade) |
| Better Writing | The placement guide pointed maintainers to deleted paths and misstated the model requirements. [Publication review](../claude/branches/__completed__/code-placement/review.md#4-correct-the-published-placement-guide) |
| Better Reviewing | waiting for a real failure |

## Integration and migration

The [ownership map](MAP.md#relationships) is the source for optional exchanges. Invoke a collaborator only when its work is needed and available. Share the required output or source reference. Skill use grants no additional permissions.

Better Planning carries phase gates and milestone status from the former workflow proposal. Better Agents carries worker context selection and refresh from the former context proposal. Routine context selection and external research use the acting agent’s available tools and task criteria. Build now and Later reflect the [original design order](MAP.md#build-order).

## Example of agent-driven work

| Stage | Responsible party | Output |
| --- | --- | --- |
| Clarify a material ambiguity | Better Alignment and the owner | Agreed outcome and criteria, with any outstanding decision recorded. |
| Plan and execute | Acting agent using the project and host tools | A sequenced plan where needed, tracked progress, and the requested deliverable. |
| Check the result | Better Verification | A verdict and evidence for the named target and acceptance scope. |
| Resume after interruption when needed | Better Recovery | Reconciled state and a safe next action, or a specific unresolved blocker. |

## Authoritative information

- **Owner intent and criteria** live in the task’s agreement or authoritative project source. Better Alignment records the interpretation and decisions. The owner retains decision authority.
- **The implementation plan and current milestone state** live in the task plan or native tracker. Better Planning owns the proposed planning workflow. The acting agent applies gates.
- **Repository state** is authoritative in Git. Project source, configuration, and rules remain authoritative in their project locations.
- **Durable execution state** belongs to Better Recovery. A checkpoint references source artifacts, knowledge, and verdicts.
- **Scoped verification verdicts** belong to Better Verification. Evidence remains attributable to its producing check or observation.
- **Persistent learned knowledge, delegation records, retrospective proposals, and skill definitions** have the owners in the [ownership map](MAP.md#ownership). Until a later skill is built, use the task’s or workspace’s existing mechanisms.

## Design documents

Use the [design schema](SCHEMA.md) to define an independently buildable skill. Keep each skill’s additions proportional to its failure cases. The map records where existing workspace skills already provide coverage.
