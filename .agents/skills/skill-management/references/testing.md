# Behavioral testing

`scripts/check_skill.py` proves a skill is well formed. It cannot prove the
skill changes what the agent does. That needs a comparison: the same task, with
the skill and without it.

Run this when a skill's value is unproven, when trimming instructions, or after
a change to its workflow or `description`. Skip it for a skill that only wraps
a script -- test the script -- and say so in the report.

## Before any run

1. **State the claim.** One sentence: the mistake this skill prevents, or the
   result it produces. If you cannot write it, the skill has no testable
   purpose and that is the finding.
2. **Pick three tasks.** One normal, one that invites the mistake, one edge
   case. Real past work beats invented work. The prompts must not name the
   skill, quote its rules, or hint at the answer.
3. **Write the pass rules.** For each task: what counts as a pass, and what
   counts as a serious failure. Write them down before any run. Never revise a
   pass rule after seeing a result -- if a rule was wrong, report that it was.

## Arms

Two matching workspaces outside the project, identical except that one has the
skill. Both carry the project's other instructions and skills.

- Confirm the *without* arm cannot reach the skill from anywhere else -- a
  user-level skills directory, a plugin, a parent `AGENTS.md`. If it can, stop.
- Keep the pass rules, these instructions and earlier results out of both arms.
- Substitute local stand-ins for anything that sends, publishes, deletes or
  costs money.

Equivalent model, effort and tool access in both arms. Record which.

## Runs

- Each task once per arm, fresh session, same starting files.
- Repeat a task twice more in both arms when it failed, or when the arms
  disagreed. A difference is real when it holds in 2 of 3 runs.
- Routing: three prompts that should load the skill and three near-misses that
  should not, once each. Near-misses are the adjacent tasks a neighbouring
  skill owns.
- A run spoiled by the test setup is fixed and rerun; list every discarded run
  and why. Never discard a run for what the agent did.

Judge the files and commands, not the agent's summary of them.

## Deciding

| With | Without | Do |
|---|---|---|
| Pass | Fail | Keep. |
| Pass | Pass | Try harder tasks or a bare project. Still no difference: trim to the part that is a mandatory policy, and keep only that. |
| Fail | Fail | The instructions do not solve the problem. Fix them, or retire the skill. |
| Fail | Pass | The skill is making things worse. Fix now or disable. |

Both arms passing is not automatic grounds for deletion: a mandatory policy or
an approval boundary stays regardless of whether the model complied this time.
That is the owner's call, not the test's.

Loads at the wrong time but helps when loaded: change the `description` only,
then rerun the six routing prompts and any task that failed.

## Reporting

- The table above, per task, with time or step count for both arms.
- Which routing prompts loaded the skill, against what was expected.
- The evidence behind every failure or difference -- file contents, commands,
  diffs.
- Instructions the agent ignored, misread, or never needed.
- One recommendation: keep, fix, trim or retire, with the reason.
- The smallest wording changes that would fix what failed, as before/after.
- What the test does not prove. It covers the tasks, model and project used,
  and nothing else.

Do not claim improvement or equivalence from a single run.
