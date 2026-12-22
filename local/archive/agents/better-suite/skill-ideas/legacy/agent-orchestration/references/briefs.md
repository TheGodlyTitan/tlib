# Briefs and Returns

Answers: what does a dispatched agent need, and what must come back?

## The brief

A brief is run in a fresh shell by an agent with no history. Everything it
needs is in the brief or reachable from a path the brief names.

| Field           | Content
|-----------------|--------
| **Goal**        | One sentence on what is different, or known, afterwards.
| **Deliverable** | The single artifact: a file path, a committed change, or the exact shape of the answer.
| **Inputs**      | Paths, sections, or commands that produce the context. Not prose restating what a file already says.
| **Boundaries**  | What it may touch and what it must not. For writes, exact paths or exclusions.
| **Steps**       | Ordered actions, only where order matters or a step is non-obvious.
| **Check**       | The exact command, from a stated working directory, that decides acceptance.
| **Stop**        | Conditions that end the task early: blocked, out of scope, answer found.
| **Return**      | The fields below.

Keep it short enough that writing it is cheaper than doing the work.
If it is not, that is the signal not to delegate.

## Context minimization

- Name the path; do not paste the file. The agent reads what it needs.
- Give the section, not the document. A whole standard where one rule
  applies costs the agent a read you already paid for.
- Pass resolved paths and identifiers, never placeholders the agent must
  guess.
- Exclude the workflow machinery around the task. A worker needs its task,
  not the process that produced it.
- One task per agent. Two unrelated tasks in one brief means neither
  return can be checked cleanly.

## The return

| Field           | Content
|-----------------|--------
| **Status**      | Done, partial, or blocked.
| **Deliverable** | Path, commit, or the answer itself.
| **Evidence**    | The check command, where it ran, and its result. Failure excerpts, not full logs.
| **Deviations**  | Anything done differently from the brief, and why.
| **Blockers**    | What stopped it and what would clear it.

Ask for summary output. A return that pastes a full test log has moved the
context problem rather than solved it.

## Accepting or rejecting

1. Compare the deliverable against the brief's goal and boundaries. Work
   outside the boundary is rejected even when correct.
2. Re-run the check yourself for anything that wrote. Bind a recorded
   result to a commit only after confirming identical content, scope and
   environment.
3. On failure, allow one retry: dispatch a fresh agent with the starting
   state, the relevant diff and the failure output. Record the failure and
   any tier increase with its reason before dispatching.
4. After two failures, stop and record the block and what would clear it.
   Never reset attempts on a resume.
