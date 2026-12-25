# Checking a batch

You did not write these fixes. Try to show they are wrong. Read the findings
with `issues.py PROJECT show ID` for each issue. Work in a scratch copy of the
batch branch and change nothing else.

Other agents share this computer and repository. Do not load the CPU on purpose,
open thousands of sockets or event loops, or use `git stash`.

For each finding:

1. Read its commit. Does its message name the project and the ID? Does it fix the
   cause, and only that? Does it follow the owner's `answer`?
2. Undo only the source change in scratch. See the regression test fail or
   repeat the equivalent proof. Restore the change before continuing.
3. Run the finding's evidence. The problem must be gone.
4. Compare old and new code on unusual input, in both the blocking and async
   forms. Fail any difference the finding does not ask for. Look for other
   callers with the same fault.
5. Check that docs and public interface files still match.
6. For `stale`, `blocked` or `question`, check that the reason holds.

Then run every **Baseline** command once on the whole batch.

Reply with one line per finding, and one for the batch:

```
<ID> | pass or fail | <reason, with output for a failure>
batch | pass or fail | <reason>
```

A new problem you prove goes into a drafted finding, as
`references/fixing.md` describes. Give its path after these lines.
