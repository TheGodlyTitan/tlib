# Skills vs. Rules

## Overview

Defines the distinction between skills and rules, their responsibilities,
and how they should interact within the agent infrastructure.

## Context

Skills and rules have overlapping responsibilities in the existing
agent infrastructure. Codebase standards are often embedded within
skills, resulting in duplicated instructions, inconsistent standards
and unnecessary context consumption.

These responsibilities should be separated.

- Rules define WHAT must be true.
- Skills define HOW something is done.
- Scripts perform deterministic operations.
- Hooks define WHEN operations are triggered.

## Rules

Rules define mandatory standards, constraints and invariants that
agents must follow when working within the codebase.

Examples:

- Codebase architecture and conventions.
- Naming, typing and docstring standards.
- Testing and verification requirements.
- Agent behaviour and Owner approval boundaries.
- Security and dependency restrictions.

Rules should:

- Be concise, explicit and actionable.
- Have a single source of truth.
- Be scoped to relevant files and directories where possible.
- Avoid defining implementation workflows.
- Reference deterministic enforcement mechanisms where available.

## Skills

Skills define repeatable workflows for achieving a specific outcome
while complying with applicable rules.

A skill is a chain of steps performed by one of three executors:

- Owner - Human authority, judgment and preferences.
- Agent - Probabilistic reasoning and generation.
- Code  - Cheap, deterministic and repeatable execution.

Skills should:

- Define how something is done.
- Reference applicable rules rather than duplicate them.
- Assign an executor to each workflow step.
- Delegate deterministic operations to reusable scripts.
- Define inputs, outputs and completion criteria.
- Include verification gates where appropriate.
- Be reusable across implementations and agent sessions.

## Example

### Rule: Docstring Standards

Defines what a valid docstring must satisfy.

- Use Google-style docstrings.
- Do not repeat information available in type annotations.
- Document non-obvious behaviour.
- Preserve public API behaviour.

### Skill: Docstring Refactoring

Defines how to bring existing docstrings into compliance.

1. [Code] Identify non-compliant docstrings.
2. [Agent] Interpret existing function behaviour.
3. [Agent] Refactor according to the applicable rules.
4. [Code] Validate docstring structure.
5. [Code] Compare public API schemas.
6. [Code] Run regression tests.
7. [Owner] Resolve intentional behavioural changes.

The standard exists independently of the workflow used to achieve it.

## Deterministic Enforcement

Rules communicate standards, but do not guarantee compliance.

Where a standard can be enforced deterministically, it should be
implemented through existing or new:

- Linters.
- Type checkers.
- Validation scripts.
- Automated tests.
- CI checks.

The rule should reference the authoritative enforcement mechanism
rather than duplicate its configuration.

Skills should invoke these mechanisms as part of their workflow.
Hooks should trigger them automatically where appropriate.

Prefer deterministic enforcement over probabilistic compliance.

## Directory Structure

.claude/
├── rules/
│   ├── agent/
│   │   ├── behaviour.md
│   │   └── skill-development.md
│   └── codebase/
│       ├── architecture.md
│       ├── naming.md
│       ├── docstrings.md
│       └── testing.md
├── skills/
│   ├── refactoring/
│   ├── code-review/
│   ├── branch-workflow/
│   └── agent-retrospective/
├── scripts/
├── hooks/
└── memory/

## Implementation Ideas

- Audit existing skills for embedded standards.
- Extract codebase standards into dedicated rules.
- Extract workflows from rules into dedicated skills.
- Identify duplicated and contradictory instructions.
- Identify implicit standards within the existing codebase.
- Map skill steps to Owner, Agent and Code executors.
- Convert deterministic skill steps into reusable scripts.
- Identify rules that can be enforced through existing tooling.
- Scope rules to reduce unnecessary context consumption.
- Ensure skills reference authoritative standards.
- Remove redundant instructions once deterministic enforcement exists.

## Continuous Improvement

The retrospective skill should identify:

- Standards incorrectly stored within skills.
- Workflows incorrectly stored within rules.
- Missing, ambiguous or outdated standards.
- Skills that duplicate existing rules or workflows.
- Rules that could be enforced deterministically.
- Skills that rely unnecessarily on probabilistic execution.
- Opportunities to reduce context and token consumption.

Findings should be consolidated within .claude/memory/ and promoted
into the appropriate infrastructure following Owner approval.

## Open Questions

- How should skills discover their applicable rules?
- How should conflicting rules be resolved?
- Which standards should be globally loaded or path-scoped?
- How should compliance with non-deterministic rules be verified?
- When should an existing rule be replaced by automated enforcement?
- How should rules, skills and scripts be tested for consistency?

## Goal

Create a clear separation of responsibilities between standards,
workflows and execution.

Rules define correctness.
Skills define the process.
Code enforces what can be enforced deterministically.

Agents should spend their reasoning on problems requiring intelligence,
rather than rediscovering standards, inventing workflows or manually
performing deterministic operations.