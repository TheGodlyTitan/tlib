# Agent Development Principles

Skills are the primary mechanism for defining reusable capabilities, workflows and standards.

Do not create specialized agents solely to encapsulate domain knowledge, instructions, personas or workflows. These belong in skills.

A specialized agent must justify its existence through at least one of the following:

- Context isolation
- Independent verification
- Model or computational cost optimization
- Tool or permission isolation
- Parallel execution
- Independent task ownership

Agents must reuse existing skills and scripts rather than duplicate their functionality.

Prefer the following execution hierarchy:

1. Code, when the operation is deterministic.
2. The primary agent using a skill, when reasoning is required.
3. A delegated agent, when execution isolation provides a measurable or clearly justified benefit.
4. The Owner, when human authority or judgment is required.

Do not introduce additional agents when the primary agent can perform the same work effectively using an existing skill.