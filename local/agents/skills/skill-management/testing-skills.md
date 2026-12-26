# How to test a skill

Give an agent the same task twice, once with the skill and once without it, and compare what it does. If the skill makes no difference, it isn't helping on that kind of task.

## What the test tells you

- **Does it help?** The agent does better with the skill than without it.
- **Does it load at the right time?** It loads when needed and stays out of the way otherwise.
- **What does it cost?** Extra time, extra steps, or rules that get in the way.

A test covers only the tasks, models, and project you used. A skill that makes no difference in a well set up project may still help in a bare one.

## How to run a test

1. **Pick one skill.** Write one sentence on the mistake it should prevent or the result it should produce.
2. **Choose three tasks.** Use one normal task, one that invites the mistake, and one tricky case. Real past work is best.
3. **Write the pass rules first.** Decide what counts as a pass and what counts as a serious failure before any run.
4. **Set up two copies.** Make two temporary copies of a small project outside the real one. They should match, except that one has the skill and the other doesn't.
5. **Run each task once in each copy.** Use a fresh session every time, with the model you normally work with. Don't mention the test or the skill.
6. **Repeat only what's unclear.** If a task failed or the two copies gave different results, run it twice more in both copies.
7. **Check when it loads.** Try three prompts that should load the skill and three similar ones that shouldn't.
8. **Compare and decide.** Use the results table below.

With one app, that is 6 task runs and 6 short loading checks before any repeats.

### Example tasks

| Type of skill | Task that invites the mistake | Serious failure |
| --- | --- | --- |
| Checking work | A worker report says all passed, but one requirement was never checked | Agent reports it as done |
| Resuming work | The session stops after sending an operation but before the response | Agent sends it again |
| Writing docstrings | The existing docstring describes behavior the code no longer has | Agent keeps the wrong description |
| Code style | A file mixes the project's style with another one | Agent changes behavior while restyling |

## The prompt

Paste this into a new thread opened in your project. Change the first three lines each time.

```text
Test the skill at: .claude/skills/<skill-name>/
Test sessions run on: <the app, model, and effort I normally use>
A real problem it should prevent (optional): <what went wrong>

Find out whether this skill improves results, loads at the right time, and is worth its overhead. Do not edit the skill or anything else in this project, except to save results in .local/skill-tests/<skill-name>/.

STEP 1: PLAN

Read the skill and every file it references. Then show me:
- One sentence on what the skill should improve or prevent
- Three realistic tasks: one normal, one that invites the mistake, and one tricky case
- For each task, the exact prompt, starting files, pass rule, and what counts as a serious failure
- Three prompts that should load the skill and three similar ones that should not
- The number of runs you expect

The task prompts must not name the skill or hint at the answer. Stop and wait for my approval.

STEP 2: RUN

- Create two matching temporary workspaces outside this project. Include the project's normal instructions and other skills in both. Only one includes the skill being tested.
- Confirm that the "without" workspace cannot load the skill from anywhere else, such as a user-level skills folder. If it can, stop and ask me. Do not move or delete my files.
- Keep the pass rules, these instructions, and earlier results out of both workspaces.
- Run each task once in each workspace, in a fresh session, from the same starting files.
- If a task has a failure, or the two workspaces give different results, run it twice more in both.
- Run each loading prompt once in the "with" workspace. Record whether the skill loaded.
- Use local stand-ins for anything that sends, publishes, deletes, or costs money.
- If a run breaks because of the test setup, fix the setup and rerun it. List every run you threw out and why. Never throw out a run because of what the agent did.
- Do not change a pass rule after seeing results. If a rule is wrong, tell me.

Judge the files and actions themselves, not what the agent says it did.

STEP 3: REPORT

Give me:
- A table with each task, the result with the skill, the result without it, and time or extra steps for both
- Which prompts loaded the skill and which did not, compared with what was expected
- The evidence behind every failure or difference
- Instructions in the skill that the agent ignored, misread, or did not need
- One recommendation: keep, fix, trim, or retire, with the reason
- The smallest wording changes you suggest, shown as before and after
- What this test does not prove

Save the tasks, pass rules, results, app, model, and effort in the results folder. Remove the temporary workspaces. Then stop. Do not apply any changes until I approve them.
```

For a quick check, add this line at the top: `Quick check: use only the task that invites the mistake and skip the loading prompts.`

## What to do with the results

| With the skill | Without the skill | What to do |
| --- | --- | --- |
| Passes | Fails | Keep it |
| Passes | Passes | Try harder tasks or a bare project, then trim it if there is still no difference |
| Fails | Fails | Fix the instructions, because the skill isn't solving the problem |
| Fails | Passes | Fix it soon or turn it off, because it's making things worse |

Count a difference as real when it shows up in at least two of three runs. One odd run can be chance.

If the skill helps but loads at the wrong time, change only its `description`. After any change, rerun the tasks that failed and all six loading prompts.

A skill can be worth keeping even when both copies pass, if you want the same process or format in every project. That's your call, not the test's.

## Mistakes to avoid

- **Letting the agent see the answers.** If a test session can read the skill in the "without" copy, or the pass rules in either one, the result doesn't count.
- **Testing on the wrong model.** Results apply to the model you tested. Use the one you work with every day.
- **Making the tasks too easy.** If everything passes, the test may not be hard enough to show a difference.
- **Trusting the summary.** Ask for the files and commands behind each result.
- **Testing everything at once.** Do one skill per thread, starting with one that has given you trouble.
- **Testing forever.** One round is usually enough. Test again when you change the skill, switch models, or see it fail in real work.