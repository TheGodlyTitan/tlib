# Knowledge separation and instruction minimalism

## Classification

| Category | Definition | Treatment |
|---|---|---|
| Model knowledge | General knowledge, reasoning, programming concepts and established practices the target model already has. | Omit unless evidence shows a reliability gap. |
| Skill knowledge | Decisions, constraints, workflows, standards, implementation preferences and acceptance criteria. | Encode in the skill or its scripts. |
| Project knowledge | Repository-specific facts, architecture, domain concepts, configuration, existing implementations and system state. | Discover from, or cite, the authoritative project source. |

Distinguish descriptive project facts from prescriptive project rules. Project
decisions and standards may belong in a project-scoped skill; project facts
retrievable from their source do not. Where compliance with an external source
matters, require retrieval and compliance instead of copying the source.

## Admission criteria

Include an instruction only when it does at least one of these:

- Resolves ambiguity between valid implementation approaches.
- Communicates an explicit owner or project preference.
- Establishes a constraint, prohibition or required standard.
- Enforces a workflow or dependency-sensitive sequence.
- Defines an approval boundary or escalation condition.
- Establishes measurable acceptance or verification criteria.
- Addresses an observed model reliability failure.

Do not include an instruction merely because it is technically correct or
generally good practice. Do not invent owner preferences; escalate unresolved
policy decisions.

## Counterfactual removal test

For each substantive instruction:

1. Would the target model already know this without the skill?
2. Would it reliably make the intended decision without this instruction?
3. Would removing it materially change the workflow, implementation or outcome?
4. Is the information already available from an authoritative project source?
5. Can the requirement be enforced deterministically in code instead?

Remove instructions with no behavioral value. Replace duplicated project facts
with discovery steps or citations. Convert deterministic operations into
reusable scripts. Do not remove a mandatory standard or approval boundary just
because the model understands the underlying concept or complied in a limited
evaluation.

## Prescribe, do not teach

- Avoid: explain dependency injection and its benefits.
  Prefer: inject service dependencies through constructors; do not instantiate them inside business logic.
- Avoid: explain the importance of backward compatibility.
  Prefer: reject changes to public API contracts unless the owner approves them explicitly.

Include rationale only where it resolves ambiguity, guides judgment or handles
an exception. These examples illustrate instruction style; they are not project
policies.

## Ownership

Keep a single authoritative source for each requirement. The model supplies
general intelligence, the skill supplies behavioral requirements, the project
supplies implementation context. Knowledge category and executor are
independent axes: mandatory script invocation and failure handling stay in
`SKILL.md` even when the work itself is code.
