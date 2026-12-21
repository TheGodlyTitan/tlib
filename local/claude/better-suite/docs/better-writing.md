# Better Writing

Better Writing drafts and revises prose for a specific reader while preserving the facts, conditions, and decisions it was given. Use it when the requested result is wording or when an artifact needs a focused prose pass. A small edit should take one read and one rewrite.

## Case, scope, and trigger

A rewrite of “supported on Python 3.11 and 3.12 only” to “supports Python 3.11 and later” changes the promise. Writing owns prose standards, register, organization, and fidelity. Domain owners retain technical decisions and artifact structure. Load when prose is the deliverable or the owner requests a prose pass. Commit messages and routine status replies stay with their workflows.

The workspace `python-standards` overlaps on in-code prose, so keep its domain rules with Python. The project also has general writing instructions. The cost is two small references and evaluation on real edits. The strongest case against a dedicated skill is that ordinary model behavior plus project rules already handles many edits. Keep the skills testable by checking whether they preserve meaning and reduce rework. If there is no measurable gain across the two profiles, the design is thin enough to keep as shared prose guidance for other skills instead of a separate trigger.

## Workflow and components

1. **Agent** identifies the audience, requested output, and facts that must survive, such as thresholds, named versions, uncertainty, and literal commands. Ask about ambiguity only if it materially affects meaning. Adopt approved project style where available.
2. **Agent** writes the requested prose. Put the action, result, or claim the reader needs first. Use plain language, concrete verbs, and precise names already used by the project. Preserve qualifiers, avoid filler and repeated conclusions, and give the actor and conditions for instructions. Do not use em dashes in prose except where required by syntax or an exact quotation. Keep unaffected text as supplied in a targeted edit.
3. **Agent** compares an edit with its source. Use ordinary search or diff to check literals when longer edits contain many versions, numbers, or commands. For a new draft, trace factual claims to supplied material or inspected sources and omit or flag unsupported details. One sentence needs only an inline comparison and the requested rewrite. Keep no script or state.

The future `SKILL.md` owns these prose standards and routes to `references/technical.md` for operational docs, release notes, or engineering explanations, and `references/conversational.md` for messages whose relationship or tone needs attention. Select at most one by default for a longer piece. Use the core alone for a short edit. The technical reference covers explicit actors, exact commands, and versions. The conversational reference covers reader context, tone, and clear requests. Both are plain text and work on either host. Use the [map](../MAP.md#relationships) for optional exchanges. With no other skills, use the supplied text and constraints, and flag any wording that depends on an unresolved domain claim.

## End-to-end example

The owner asks for a shorter release note that keeps the version range. The agent reads the existing sentence, keeps the exact versions and the limiting word “only,” and returns “Supports Python 3.11 and 3.12 only.” A longer upgrade note would use the technical reference to separate support, steps, and checks. Neither requires a review or a structured result unless the owner requests one.

## Success criteria

- A short edit preserves quantities, exclusions, conditions, and voice, and changes only the requested prose.
- Technical and conversational fixtures use the matching profile and remain accurate when compared to the source. A behavioral instruction in a skill is never silently weakened during editing.
- Compare representative edits against ordinary project guidance, blind where practical. Judge whether readers find the main point, meaning survives, and fewer follow-up edits are needed. New-draft fixtures catch unsupported claims. Keep one-line tasks inline.

## Owner decision

**How strict should the default voice be?** Recommend direct, concise prose with audience-specific register, and explicit project or owner preferences taking precedence where they preserve meaning.
