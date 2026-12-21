# Proposing

Answers: When does something deserve to be a skill? How are candidates
found? What does a proposal contain?

Every skill starts as a proposal. An agent may propose; only the owner
approves. Nothing is written without that approval.

## Reasons to Propose

Propose a **new skill** only when at least one holds.

| Reason                   | Condition
|--------------------------|-----------
| **Unowned decision**     | The same convention question has come up more than once.
| **Repeated correction**  | The owner has corrected the same mistake more than once.
| **Repeated procedure**   | The same stable, multi-step task has been done by hand about three times, and mistakes are costly.
| **Owner request**        | The owner asks "should X be a skill?" or names a candidate.

If the topic is partly covered, propose an **update** to the existing
skill instead. Extending beats adding.

## Reasons Not to Propose

- The pattern occurred once.
- An existing skill or `CLAUDE.md` already owns the topic.
- The content is a project fact, a personal preference, or generic
  advice.
- The owner already declined it this session.

## Finding Candidates

1. Search `.claude/skills/` and `CLAUDE.md` for existing coverage first.
2. Gather evidence in the active packages. Count conforming and
   non-conforming cases.
3. Classify each pattern: deliberate, technical requirement, historical,
   accidental, or unresolved.
4. Recommend one: new skill, extend an existing skill, belongs in
   `CLAUDE.md`, already covered, or not warranted.
5. If two candidates overlap substantially, recommend merging unless
   their scopes are genuinely distinct.
6. Propose at the end of a task, never mid-task, and at most three per
   session.

## Exit Output

Per candidate:

| Field               | Contents
|---------------------|----------
| **Question**        | The name and the one question the skill answers.
| **Recommendation**  | The choice from step 4, and the reason that triggered it.
| **Scope**           | What it covers, its explicit non-scope, and the surfaces it governs.
| **Standard**        | The rules to follow, stated as the standard, not as current practice.
| **Evidence**        | File:line and counts. These stay in the proposal.
| **Overlaps**        | The skills and documents it overlaps, and which of the two is narrower on each shared surface. A proposal is chat output, so it names them freely; the skill it produces does not.
| **Owner decisions** | Everything needed before it can be written.
