# Fixing a batch

Read each assigned report with `issues.py PROJECT show ID` in the
integration checkout. Work only in your batch worktree and follow the
project's instructions and coding skills. Never edit the registry, start
other agents, call live services or write secrets.

Other agents share this computer and repository. Do not load the CPU on purpose,
open thousands of sockets or event loops, or use `git stash`.

For each finding, in the order given:

1. **Confirm it.** Read **Cause** and **Context**, then open the code they name:
   it may have moved since the hunt. Run the evidence. If the problem is gone,
   report `stale` with proof and move on.
2. **Write the test first**, in an existing test file where one fits, through
   the public interface. See it fail for the reason the finding gives.
3. **Fix the cause**, wherever **Context** says it occurs, and keep what it lists
   as existing behavior in **Context**. The finding's **Fix** is a starting point. If it is
   wrong or a smaller change works, do that and say why. The owner's
   `answer` is binding; "recommended" means the recommendation in `question`.
   Change nothing unrelated.
4. **Compare before and after.** Run the old and new code on the same unusual
   input, in both the blocking and async forms, and on the oldest supported
   dependency if the change touches one. Every difference must be one the
   finding asks for. Do this for the report's own code too: passing the suite
   is not proof.
5. **Run** the related tests, linters and type checkers.
6. **Commit** with the project and ID in the message, such as
   `endpoint BUG-0001`.
   One commit per finding, before starting the next.

| Kind | Instead of a failing test first |
|---|---|
| Docs or wording | Check the text against real behavior |
| Missing test | It passes now, and fails when you break the behavior |
| Simplification | Existing tests cover the behavior before and after |
| Performance | Measure before and after |

- Never weaken or remove a test to make it pass.
- After two failed attempts, retain the commits and report `blocked`.
- If the fix would change the public API, add a dependency or break input that
  works today, and no `answer` covers it, undo it and report `question`.
- If the patch needs an unlisted file, pause for the coordinator to replan.
  Leave the changelog to the coordinator.

After the last finding, run the full tests. Reply with one line per finding:

```
<ID> | candidate, stale, blocked or question | <commit> | <note>
```

For an additional proved issue, use the shared
`.agents/skills/bug-hunt/assets/report.md` template in scratch. Include
the originating project ID, callers and observed evidence. Return the path
for independent verification. Leave it out of this patch.
