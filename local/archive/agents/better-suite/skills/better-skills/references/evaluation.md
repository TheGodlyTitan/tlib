# Evaluation

Write the tasks, expected outcomes and pass rules before the first run. Set the
number of trials and the threshold for each host then too.

## Setup

- Use a fresh session for each run, in a clean workspace.
- Give it the project's normal instructions, settings and other skills.
- Keep the rubric, the expected answer and evaluation notes out of the workspace
  and the prompt.
- Use fixtures for anything that could change real state.

## Routing

Use the installed set of skills, since triggers compete.

| Case | Expect |
|---|---|
| Direct requests, in words users choose | This skill loads |
| Situations that need it without naming it | This skill loads |
| Near misses owned by a neighbor | The neighbor loads |
| Small tasks that need no skill | Nothing loads |

Write three to five prompts per kind, and repeat each because routing varies. Read
the trace to see what loaded. A good answer does not prove that it did.

## Behavior

Compare the same tasks with and without the skill, or with the old and new
versions. Keep the model, tools, project context and fixtures equal. Include:

- the failure that motivated the skill
- a similar valid case that must still succeed
- a case where a tool or a sibling skill is missing
- for a replacement, each known failure the old skill prevents

Record the outcome against the pass rule, along with added time, tokens and
questions. Keep infrastructure failures separate from task failures.

## Trimming

Remove one instruction or group and repeat the affected tasks. Cut it if nothing
changes, unless it states a mandatory policy or an approval boundary. Test a
script directly, not through model output.

## Reporting

Give results by host, model and fixture, with the trial counts. Mark a host you
could not run as uncovered. It never counts toward parity. Do not claim that a
skill helps when the baseline did as well, or when there are too few runs to tell.
