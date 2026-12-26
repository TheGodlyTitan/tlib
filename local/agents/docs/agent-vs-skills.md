# Agents vs. Skills

## Concept

Agents and skills have overlapping capabilities but should serve
different responsibilities within the agent infrastructure.

- Agents define WHO performs the work.
- Skills define HOW the work is performed.
- Rules define WHAT must be true.
- Scripts perform deterministic operations.

Skills should be the primary mechanism for defining reusable
capabilities, knowledge and workflows.

Specialized agents should exist to solve execution problems,
not simply to provide specialized instructions or personas.

## Skills

A skill is a repeatable workflow consisting of steps performed by
one of three executors:

- Owner - Human authority, judgment and preferences.
- Agent - Probabilistic reasoning and generation.
- Code  - Cheap, deterministic and repeatable execution.

Skills should:

- Define how something is done.
- Reference applicable rules and standards.
- Delegate deterministic operations to reusable scripts.
- Define inputs, outputs and completion criteria.
- Be reusable by the primary agent and delegated agents.
- Define when delegation is appropriate.

A skill should not require a specialized agent unless there is
a justified execution benefit.

## Agents

An agent is a probabilistic executor capable of performing work
defined by skills.

Specialized agents should primarily define execution characteristics:

- Context isolation.
- Model selection and computational cost.
- Tool access and permissions.
- Execution responsibilities.
- Input and output contracts.
- Independent verification.
- Parallel execution.

Agents should consume existing skills rather than duplicate their
instructions, workflows or domain knowledge.

## When to Create a Specialized Agent

A specialized agent should justify its existence through one or
more of the following:

- Context Isolation
    - Prevent large exploration or research tasks from consuming
      the primary agent's context.

- Independent Verification
    - Review work without inheriting the implementation agent's
      assumptions and reasoning.

- Cost Optimization
    - Use cheaper models for simpler probabilistic operations.

- Permission Isolation
    - Restrict agents to specific tools, files or operations.

- Parallelization
    - Execute independent tasks concurrently.

- Execution Isolation
    - Allow independent implementations through worktrees or other
      isolated environments.

Do not create a specialized agent solely to encapsulate domain
knowledge, instructions or a workflow. These belong in skills.

## Execution-Specialized vs. Domain-Specialized

Prefer agents specialized by execution responsibility rather than
technical domain.

Potential execution-specialized agents:

- Explorer    - Discovers and summarizes codebase information.
- Researcher  - Investigates problems and evaluates solutions.
- Planner     - Develops implementation plans.
- Implementer - Executes scoped implementation tasks.
- Reviewer    - Independently evaluates completed work.

Domain-specific capabilities should generally exist as skills:

- Python development.
- Database migrations.
- Docstring refactoring.
- API development.
- Testing.
- Schema verification.

An implementation agent and a review agent should be able to consume
the same domain-specific skill without duplicating its contents.

These roles are examples, not a requirement to create five agents.
Prefer built-in agents where they satisfy the execution requirements.

## Execution Decision

For each workflow step, determine the appropriate executor:

1. Can the operation be performed deterministically?
   - Use Code.

2. Does the operation require human authority or preferences?
   - Use the Owner.

3. Does the operation require probabilistic reasoning?
   - Use the primary Agent with the applicable skill.

4. Would execution isolation provide a meaningful benefit?
   - Delegate to a subagent.

Delegation should be justified by its benefits rather than treated
as the default approach to every task.

## Agent Orchestration

Skills should define how agents are orchestrated when delegation
is appropriate.

The primary agent should:

- Decompose work into independently verifiable deliverables.
- Identify dependencies between tasks.
- Select appropriate agents and models.
- Provide only the context required for each task.
- Reference applicable skills and rules.
- Define expected outputs and acceptance criteria.
- Prevent duplicated work and conflicting modifications.
- Verify delegated outputs before progressing.

Deterministic orchestration operations should be implemented as
reusable scripts wherever practical.

## Context Engineering

Subagents can reduce context pollution within the primary agent
by performing isolated work and returning condensed findings.

However, delegation introduces its own overhead:

- Repeated context loading.
- Additional token consumption.
- Communication between agents.
- Loss of information during summarization.
- Coordination and verification costs.

Context isolation does not necessarily reduce total token consumption.

Delegation should be evaluated against both its context benefits
and its overall computational cost.

Consider using skills with forked execution contexts where supported,
rather than creating dedicated agent definitions unnecessarily.

## Proposed Structure

.claude/
├── agents/
│   ├── explorer.md
│   ├── researcher.md
│   ├── planner.md
│   ├── implementer.md
│   └── reviewer.md
├── skills/
│   ├── branch-workflow/
│   ├── refactoring/
│   ├── documentation/
│   ├── testing/
│   ├── code-review/
│   ├── context-engineering/
│   └── agent-retrospective/
├── rules/
├── scripts/
├── hooks/
└── memory/

## Principles

- Skills are the primary unit of reusable agent capability.
- Agents are interchangeable executors where practical.
- Prefer capabilities over personas.
- Prefer composition over duplication.
- Prefer deterministic execution over probabilistic execution.
- Prefer the primary agent over unnecessary delegation.
- Specialized agents must provide a justified execution benefit.
- Agents should not duplicate standards defined in rules.
- Agents should not duplicate workflows defined in skills.
- Agents should not manually perform operations handled by scripts.
- Use the cheapest capable executor without sacrificing correctness.

## Implementation Ideas

- Audit existing specialized agents.
- Identify agents that are effectively skills.
- Extract duplicated workflows and knowledge into reusable skills.
- Identify agents with overlapping execution responsibilities.
- Consolidate unnecessary specialized agents.
- Evaluate existing built-in agents before creating custom agents.
- Define standard input and output contracts for delegated work.
- Allow skills to specify execution and delegation requirements.
- Implement reusable deterministic orchestration scripts.
- Investigate model selection based on task complexity.
- Investigate skill execution within isolated subagent contexts.
- Measure the effectiveness and cost of delegation.

## Continuous Improvement

The retrospective skill should identify:

- Agents that should have been skills.
- Unnecessary delegation.
- Opportunities for beneficial delegation.
- Duplicated work between agents.
- Excessive context loading across agents.
- Inappropriate model selection.
- Missing or unclear execution responsibilities.
- Poorly scoped delegated tasks.
- Opportunities for parallel execution.
- Verification failures caused by insufficient independence.
- Probabilistic operations that could be replaced by scripts.
- Whether delegation improved quality, cost or execution time.

Proposed improvements should be recorded in
.claude/memory/improvements/ for Owner review.

## Open Questions

- Which specialized agents are actually necessary?
- Can built-in agents satisfy most execution requirements?
- When should a skill execute in a forked context?
- How should models be selected for individual workflow steps?
- How should agents discover and load applicable skills?
- How should context be transferred between agents?
- How can delegation overhead be measured?
- Which orchestration operations can be made deterministic?
- How should concurrent agents coordinate shared state?
- How should independent verification be enforced?

## Goal

Create a skill-driven rather than agent-driven architecture.

Skills define reusable capabilities and workflows.
Agents provide probabilistic execution.
Code provides deterministic execution.
The Owner provides intent, authority and judgment.

Specialized agents should exist because they improve execution,
not because they provide another location to store instructions.

The system should become more capable by improving its skills,
scripts and execution environment rather than continuously
increasing the number of specialized agents.