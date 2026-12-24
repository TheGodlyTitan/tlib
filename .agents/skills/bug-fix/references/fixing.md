# Fixing a batch

Read your findings with `findings.py show <findings.md> <ID>...`, which prints
each one's current state and its report. Work only in your worktree, and follow
the project's instructions and coding skills. Do not edit `findings.md` or the
reports, start other agents, call live services or write secrets.

Other agents share this computer and repository. Do not load the CPU on purpose,
open thousands of sockets or event loops, or use `git stash`.

For each finding, in the order given:

1. **Confirm it.** Read **Cause** and **Context**, then open the code they name:
   it may have moved since the hunt. Run the evidence. If the problem is gone,
   report `stale` with proof and move on.
2. **Write the test first**, in an existing test file where one fits, through
   the public interface. See it fail for the reason the finding gives.
3. **Fix the cause**, wherever **Context** says it occurs, and keep what it lists
   under **Must keep working**. The finding's **Fix** is a starting point. If it is
   wrong or a smaller change works, do that and say why. The owner's
   `answer` is binding; "recommended" means the recommendation in `question`.
   Change nothing unrelated.
4. **Compare before and after.** Run the old and new code on the same unusual
   input, in both the blocking and async forms, and on the oldest supported
   dependency if the change touches one. Every difference must be one the
   finding asks for. Do this for the report's own code too: passing the suite
   is not proof.
5. **Run** the related tests, linters and type checkers.
6. **Commit** with the hunt and the ID in the message, such as
   `endpoint-002 engine.exchange-01`, since another hunt can have the same ID.
   One commit per finding, before starting the next.

| Kind | Instead of a failing test first |
|---|---|
| Docs or wording | Check the text against real behavior |
| Missing test | It passes now, and fails when you break the behavior |
| Simplification | Existing tests cover the behavior before and after |
| Performance | Measure before and after |

- Never weaken or remove a test to make it pass.
- After two failed attempts, undo the change and report `blocked`.
- If the fix would change the public API, add a dependency or break input that
  works today, and no `answer` covers it, undo it and report `question`.
- If you must edit a file the finding does not list, say so in your reply. Do
  not touch the changelog.

After the last finding, run the full tests. Reply with one line per finding:

```
<ID> | fixed, stale, blocked or question | <commit> | <note>
```

**A problem you meet on the way** is not fixed and not mentioned as a suspicion.
Prove it at once, as `.agents/skills/bug-hunt/references/standards.md` says, or
leave it out. First check that no finding in `findings.md` covers it, and that no
doc or comment says it is intended. Write it in the shape of
`.agents/skills/bug-hunt/assets/module-template.md`, from its `##` heading to
**Test**, with the ID `<module>-00` and **Verdict** `none`, in a file outside the
worktree. Give its path in your reply.
