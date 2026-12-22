# Better Skill Suite design schema

Write one independently buildable design per approved skill in `docs/<skill-name>.md`. Use the two-word `better-<word>` identifier. Open with a BLUF in two to four sentences. Order the remaining material to suit the job.

1. **BLUF.** State what the skill does, when to load it, and why it is worth building.
2. **Case for the skill.** Describe a specific failure, what changes with the skill, the build and maintenance costs, and the strongest case for skipping it. Identify which failures are observed and which are scenarios to test. Note whether an existing workspace skill should be absorbed, replaced, or depended on.
3. **Scope.** Identify the work this skill owns and where excluded work belongs. Preserve existing sources of authority and approval boundaries.
4. **Trigger.** Give realistic qualifying requests and near misses. Define when the workflow is unnecessary.
5. **Components and workflow.** Name the inputs, outputs, decisions, and steps assigned to Owner, Agent, or Code. Specify the purpose and load point of each reference. For every script, define invocation, runtime dependencies, inputs, outputs, error behavior, and necessary tests. Describe persistence only for skills that require it. Name any host-specific behavior and give a portable fallback.
6. **Relationships.** Link to the [ownership map](MAP.md#relationships) for exchanges, directions, and ownership. Describe standalone operation in the design. Keep shared request and result contracts in the design that owns them.
7. **End-to-end example.** Walk a realistic request through the result. Show the relevant components, authority decisions, and any optional handoff.
8. **Success criteria.** Name checks that distinguish correct and broken behavior. Include edge or failure cases where they matter, and compare with existing behavior when the benefit is uncertain.
9. **Open questions.** State the decisions for the owner and recommend a default for each.

Keep designs at the level needed by a fresh builder. Include a proposed file layout only where it clarifies how the components work together.
