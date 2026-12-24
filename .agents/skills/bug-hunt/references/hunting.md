# Hunting one area

Your brief names the area, its reports and the commands that work. A second
agent will try to disprove every finding, so report only what you can show.

Work through the area one module at a time, and finish and save one report
before starting the next.

1. Read the whole module with its tests and callers. Read other modules only to
   answer a specific question.
2. Test what the docstrings and guides promise, with real input and output and
   odd values: empty, huge, nested, wrong type, and options a guide invites
   users to set. **Most serious bugs have come from this, not from reading.**
   Check any focus in `findings.md` first.
3. When you suspect something, settle it before moving on:
   - **Prove it** on every supported Python, and on the oldest dependencies if
     it touches one. Look for the reason it might be intended: callers, tests,
     comments, docs, history. If it does not reproduce or is intended, drop it.
   - **Trace it.** Find the cause and the callers. Try related input, the async
     form, and every sibling that takes the same input.
   - **Sketch the smallest fix**, and try it on **input that works today**. What
     it would refuse or change goes under **Behavior changes**, and usually
     needs a question. Under **Tried**, say honestly what you ran.
   - **Save the finding** above **Checked**, then go on.
4. Under **Checked**, list in a few lines what you tested and what held up.

| Depth | Work |
|---|---|
| `light` | Read, and check names and contract |
| `standard` | Also probe edge cases and error paths |
| `deep` | Also break the code on purpose and see whether the tests notice |

## Writing a finding

- `assets/module-template.md` shows the shape. The ID is the report's name and a
  number, such as `codecs.csv_codec-01`.
- The title is all the owner sees. Say what goes wrong for a user, in plain words.
- Write for an agent that has never seen this code and must fix it from your
  report alone. Put what you learned about callers, twins and tests under
  **Cause** and **Context**, one fact per line. Never pad: `none` is a fine answer.
- If the fix belongs in another module, prove the bug anyway, keep it in the
  report you are on, and list that module under **Files**. Do not go on to review
  that module.
- Leave **Verdict** as `none` and **Verified** empty.

Set each report to `Stage: hunted` when its module is done, and run
`findings.py check <report>` until it is clean.

Reply with one line per module and nothing else, adding what you could not check:

```
<module> | <finding IDs, or none>
```
