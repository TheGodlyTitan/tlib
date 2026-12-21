# Skill - Skill Management

## Overview

governs the entire lifecycle of an agent skill, from identifying the need for a skill to eventually retiring it.

## Front Matter

```yaml
name:
description:
metadata:
    version: 1.0.0
    category: 
    tags:
```

## 1. Skill Lifecycle

| Stage | Name | Description
|-------|------|------------
| 1 | Discovery | Identify the need for a new skill or an improvement.
| 2 | Design | Define responsibilities, boundaries and workflow.
| 3 | Creation | Implement instructions, references and scripts.
| 4 | Validation | Verify structure, conventions and dependencies.
| 5 | Testing | Evaluate invocation, execution and output quality.
| 6 | Deployment | Register and make the skill available to agents.
| 7 | Evaluation | Measure effectiveness and resource consumption.
| 8 | Maintenance | Update, consolidate, refactor and repair skills.
| 9 | Retirement | Deprecate or remove obsolete skills.

## 2. Core Responsibilities

Responsibility	Purpose
Skill discovery	Identify missing capabilities and existing reusable skills.
Skill design	Define scope, responsibilities, exclusions and workflow.
Skill generation	Create new skills using established standards.
Skill updating	Modify existing skills based on requirements or feedback.
Skill validation	Verify structural and standards compliance.
Skill testing	Verify that skills produce their intended outcomes.
Skill evaluation	Measure effectiveness, reliability and token consumption.
Skill optimization	Reduce unnecessary instructions and execution overhead.
Skill refactoring	Improve internal structure without changing intended behavior.
Skill decomposition	Separate overly broad skills into focused skills.
Skill consolidation	Merge redundant or overlapping skills.
Skill organization	Maintain the skill catalog and directory structure.
Dependency management	Maintain relationships and dependencies between skills.
Script extraction	Convert deterministic instructions into reusable scripts.
Skill integration	Ensure skills work together within larger workflows.
Skill versioning	Track changes and maintain compatibility.
Skill retirement	Deprecate and remove obsolete skills.

## 3. Skill testing
I would treat testing as a major component of skill management, rather than simply checking whether a skill is correctly formatted.
Test type	What it verifies	Executor
Structure	Required files and directories exist.	Code
Schema	Frontmatter and metadata are valid.	Code
References	Referenced files and skills exist.	Code
Script testing	Deterministic operations work correctly.	Code
Invocation	The skill activates under appropriate conditions.	Agent
Execution	The agent follows the prescribed workflow.	Agent
Output	The result satisfies the skill's intended purpose.	Agent / Code
Regression	Updates do not break existing behavior.	Agent / Code
Integration	Related skills work together correctly.	Agent / Code
Efficiency	Token consumption, execution time and tool usage.	Code
Acceptance	The skill meets the owner's expectations.	Owner
Ideally, every skill with measurable functionality should have test cases that can be reused when the skill is updated.

## 4. Skill quality standards
The skill-management skill should ensure every skill meets the following standards:
- Purpose: Solves a clearly defined problem.
- Scope: Owns a distinct set of responsibilities.
- Invocation: Defines when it should and should not be used.
- Workflow: Provides an actionable sequence of steps.
- Determinism: Delegates deterministic operations to scripts.
- Separation: References rules rather than duplicating them.
- Context efficiency: Loads supporting information only when needed.
- Composability: Can work alongside other skills.
- Testability: Has identifiable success and failure conditions.
- Portability: Avoids unnecessary project-specific dependencies.
- Maintainability: Can be updated without introducing inconsistencies.

## 5. Continuous improvement

Skills should not be updated simply because an agent thinks it can improve the wording. Updates should be driven by observed failures, changed requirements, measurable inefficiencies or newly discovered capabilities.

```mermaid
flowchart TD
    A[Use Skill] --> B[Collect Evidence]
    B --> C[Evaluate]
    C --> D[Propose Change]
    D --> E[Update & Test]
    E --> F[Deploy]
    F --> A
```