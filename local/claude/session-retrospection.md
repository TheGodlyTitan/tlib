# Session Retrospection

Every session ends with a retrospection:

How can we change the agent's working environment so that the next agent can achieve the same or 
better results with less effort, fewer mistakes and less owner intervention?

## Questions it should ask itself

**Execution and workflow**
- If I were to perform this task again, what would I do differently?
- Did I perform steps in the optimal order?
- What work was unnecessary?
- What work had to be repeated?
- Did I discover important dependencies too late?
- Could I have identified blockers before beginning implementation?
- Could the workflow be simplified without sacrificing quality?
- What worked particularly well and should be standardized?

**Deterministic execution and scripts**
- What did I do that did not actually require intelligence?
- What operations did I perform manually that could have been scripted?
- Did I repeatedly construct similar commands?
- Did I repeatedly parse, transform, compare or validate information?
- Did I use an agent where deterministic code would have been sufficient?
- Were existing scripts difficult to discover or use?
- Could existing scripts be made more reusable, reliable or efficient?
- Could a script prevent any of the mistakes I made?

**Skills**
- Did I follow the appropriate existing skills?
- Were any skills missing, incomplete, ambiguous or outdated?
- Did I have to invent a workflow that should already have existed?
- Did existing skills contain unnecessary probabilistic steps?
- Could multiple skills be consolidated?
- Did a skill provide knowledge without defining an actionable workflow?
- Were the skill's inputs, outputs and completion criteria sufficiently clear?
- Could a future agent reproduce my successful approach by following a skill?

**Context engineering**
- What information should I have received before starting?
- What information did I have to discover independently?
- What context did I load but never use?
- Did I read the same files repeatedly?
- Did I spend tokens understanding something that could have been summarized?
- Were instructions contradictory, ambiguous or outdated?
- Did I lose important information during context compaction?
- Could information have been loaded progressively rather than upfront?

**Rules and standards**
- Did I violate or misunderstand any existing standards?
- Were any standards ambiguous?
- Did I have to infer conventions from the codebase?
- Did the owner correct behaviour that should have been governed by a rule?
- Could an existing rule be replaced with automated enforcement?
- Are there unnecessary rules consuming context?
- Did I encounter a situation where two rules contradicted each other?

**Agent delegation and orchestration**
- Did I delegate work that I could have completed more efficiently myself?
- Did I perform work that should have been delegated?
- Did subagents duplicate each other's work?
- Were delegated tasks sufficiently scoped?
- Did subagents receive too much or too little context?
- Could independent verification have caught mistakes earlier?
- Could a cheaper model have completed any of the tasks?
- Was the overhead of orchestration justified by its benefits?

**Verification and reliability**
- What mistakes did I make?
- Why were those mistakes possible?
- At what earliest point could they have been detected?
- Did I verify assumptions before acting on them?
- Were verification steps unnecessarily manual?
- Did I test the correct behaviour?
- Could automated tests, scripts or hooks prevent recurrence?
- Did I make any claims that were not supported by evidence?

**Owner interaction**
- What did the owner have to explain or correct?
- Did I ask questions that I could have answered independently?
- Did I make decisions that should have required owner approval?
- Could I have presented decisions more clearly?
- Did I misunderstand the owner's intent?
- Did I discover a recurring owner preference that should become a persistent instruction?
- Could future agents require less owner intervention without exceeding their authority?

**Token and computational efficiency**
- Where did I spend the most tokens?
- Which reasoning produced little or no value?
- How much work was discarded or repeated?
- Did I generate unnecessarily large outputs?
- Did I repeatedly reason about the same problem?
- Could a less capable model complete this task with better tooling?
- Could I achieve the same outcome with half the tokens, and what would need to change?

**Memory and knowledge retention**
- What did I learn that future agents would benefit from knowing?
- What knowledge did I rediscover that should already have been recorded?
- Is this knowledge specific to the task or generally applicable?
- Does this finding already exist in memory?
- Does this session contradict or supersede existing memory?
- Should this knowledge become a rule, skill, script or documentation update?
- What knowledge should not be retained?
