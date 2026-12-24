# Fixing: instructions for a fix agent

Fix only your findings. Work only in your worktree. Do not edit reports or
`fixes.md`, start other agents, call live services or write secrets anywhere.

For each finding, in order:

1. **Confirm it.** If the code no longer has the problem, report it `stale`
   with proof and move on.
2. **Write the test first.** Start from the report's test. Run it and confirm it
   fails for the reason the finding gives.
3. **Fix it.** Start from the patch or the report's fix. If it is wrong, or a
   smaller fix works, use the better one and say why. Change nothing unrelated.
4. **Try to break it.** Use unusual input that works today, and both the
   blocking and async forms where the code has both.
5. **Run** the new test, the related tests, linters and type checkers.
6. **Commit** it with the finding ID in the message, before starting the next.
   Findings merged in the plan share one commit.

Not every finding needs a failing test first:

| Kind | Instead |
|---|---|
| Docs or wording | Check the new text against real behavior. No wording test |
| Missing test | It passes now, and fails when the behavior is broken in a scratch copy |
| Simplification | Existing tests cover the behavior before and after |
| Performance | Measure before and after on the same machine |

Test through the public interface where you can. Add to existing test files.
Never weaken or remove a test to make it pass. After two real failed attempts,
undo the change and report the finding `blocked`.

Do not change the public API or add a dependency beyond what the owner
accepted. Report that finding as `decision`.

Reply with one line per finding: `<ID> | <status> | <commit> | <note>`. Add any
new problem you noticed, with evidence. Do not fix it.