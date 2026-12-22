# Branch Workflow

## Overview

Defines the standard lifecycle for discovering, planning, implementing,
verifying and completing codebase improvements.

## Context

Every substantial upgrade, feature, refactor or implementation should
be developed on its own branch and merged into the main branch once
finalized and verified.

Branches provide isolated development environments, allowing changes
to be reviewed, tested, modified or reverted without destabilizing main.

## Workflow

### 1. Discover & Brainstorm

The Owner, Agent, or both collaboratively identify areas of the
codebase to improve, upgrade or implement.

- Explore problems and opportunities.
- Record ideas, requirements and observations.
- Identify potential dependencies and constraints.
- Store findings in notes.md.

### 2. Propose & Plan

Develop the initial ideas into a cohesive implementation proposal.

- Inspect the existing codebase.
- Define scope, objectives and expected outcomes.
- Identify applicable rules, skills and scripts.
- Break implementation into independently verifiable deliverables.
- Define acceptance criteria and verification requirements.
- Identify decisions requiring Owner approval.
- Store the implementation plan in proposal.md.

### 3. Develop & Implement

The primary Agent coordinates implementation, delegating to subagents
where execution isolation or parallelization provides value.

- Follow applicable rules and skills.
- Delegate deterministic operations to scripts.
- Implement changes in small, independently testable deliverables.
- Gate progression on successful verification.
- Record progress, decisions and blockers in progress.md.
- Avoid unrelated changes and unnecessary scope expansion.

### 4. Review & Verify

Review the completed implementation before merging.

- Verify implementation against the proposal.
- Check compliance with codebase standards.
- Run applicable tests, linters and validation scripts.
- Identify regressions, unintended changes and missed requirements.
- Use independent review where appropriate.
- Resolve outstanding issues and document approved exceptions.

### 5. Finish & Merge

Finalize the implementation and prepare it for publication.

- Confirm all acceptance criteria have been satisfied.
- Ensure required Owner approvals have been obtained.
- Merge the completed branch into main.
- Archive the branch documentation.
- Clean up temporary branches, worktrees and execution state.
- Leave remote publication to the Owner unless explicitly authorized.

### 6. Retrospection

Review the execution process, not just the completed implementation.

- Identify mistakes, inefficiencies and unnecessary work.
- Identify opportunities to improve skills, scripts, rules and hooks.
- Identify opportunities to transfer deterministic work from Agent to Code.
- Extract reusable lessons and operational knowledge.
- Propose improvements to the agent infrastructure.
- Store findings under .claude/memory/.

Retrospection should occur after every work session, with a final
branch-level retrospective upon completion.

## Directory Structure
```text
.claude/
├── branches/
│   ├── complete/
│   │   └── <completed-branch>/
│   │       ├── owner-notes.md
│   │       ├── proposal.md
│   │       └── progress.md
│   ├── in-progress/
│   │   └── <current-branch>/
│   │       ├── owner-notes.md
│   │       ├── proposal.md
│   │       └── progress.md
│   └── backlogged/
│       └── <proposed-branch>/
│           └── owner-notes.md
│
└── memory/
    ├── index.md
    ├── retrospectives/
    │   ├── sessions/
    │   └── branches/
    ├── lessons/
    ├── improvements/
    └── decisions/
```

## Directory Responsibilities

- complete/     - Completed implementations that have been merged.
- in-progress/  - Active implementations and development plans.
- backlogged/   - Proposed implementations and undeveloped ideas.
- memory/       - Persistent learning across branches and sessions.

## Document Responsibilities

- notes.md    - Initial ideas, observations and brainstorming.
- proposal.md - Implementation scope, plan and acceptance criteria.
- progress.md - Deliverable status, decisions, blockers and verification.

## Principles

- Every substantial implementation follows a defined lifecycle.
- Every deliverable should be independently verifiable.
- Every workflow step is assigned to Owner, Agent or Code.
- Deterministic operations should be implemented as reusable scripts.
- Progression should be gated by evidence, not agent confidence.
- Branch documentation records the implementation.
- Memory retains reusable knowledge gained from the implementation.
- Every completed implementation should improve the codebase and,
  where possible, the system through which it was developed.

## Implementation Ideas

- Create a branch-workflow skill to orchestrate the lifecycle.
- Create scripts for branch creation, status tracking and archival.
- Automate directory transitions based on verified branch state.
- Define verification gates for each implementation phase.
- Integrate the retrospective skill into session and branch completion.
- Make progress.md resumable across multiple agent sessions.
- Prevent agents from merging unverified implementations.
- Avoid duplicating information already available through Git.

## Open Questions

- How should branch documentation be synchronized across worktrees?
- Should branch documentation be committed to Git or stored locally?
- How should backlogged ideas be prioritized?
- Which transitions require explicit Owner approval?
- How much completed branch documentation should be retained?
- How should abandoned or partially completed branches be handled?
- Can lifecycle transitions be enforced deterministically?

## Goal

Create a predictable, repeatable and verifiable development lifecycle
that allows agents to execute substantial implementations autonomously
while preserving Owner control, codebase stability and continuous
improvement.