# Prose and instructions

Use the project's prose standards when they exist. Judge substance against the
artifact's own requirements.

## Any document

- **Truth:** open what it cites. Check that paths, commands, versions, names and
  numbers match. A guide that points to a deleted path is a defect however well it
  reads.
- **Agreement:** compare sections that state the same fact. Conflicting
  statements are usually worse than a missing one.
- **Completeness:** can the intended reader do the job with only this?
- **Clarity:** name a misreading a reasonable reader would make. "Unclear" without
  one is a preference.

## Proposals and designs

- Does the evidence support the problem as stated?
- Are the cost, the strongest objection and the do-nothing option presented
  fairly?
- Does every accepted decision have an owner and a place in the plan?
- Which assumption, if wrong, sinks it? Has it been checked?

## Instructions for agents

- **Trigger:** name a request that should load it and would not, and one that
  would load it wrongly. Compare with neighboring descriptions.
- **Execution:** walk one real case through. Every input a step needs must exist by
  then, and every branch must end somewhere.
- **Conflicts:** look for two rules that give different answers to one case.
- **References:** every file, script, flag and exit code it names must exist and
  behave as described.
- **Authority:** it must not grant permissions, or assign the owner's decisions to
  the agent.
- **Weight:** an instruction the agent would follow anyway is cost without effect.
