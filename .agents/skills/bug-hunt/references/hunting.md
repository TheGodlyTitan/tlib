# Hunting one area

A verifier will try to disprove every finding, so report only what you can show.

Work through the area one module at a time. Each has a report ready in
`<run-dir>/modules/`. Finish and save one before starting the next.

1. Add each finding above **Considered** as soon as it is proven, in the shape
   `assets/report.md` shows. The ID is the report's name and a number, such as
   `codecs.csv_codec-01`. The title is all the owner sees: say what goes wrong
   for a user, in plain words.
2. Read the whole module with its tests and callers. Read other modules only to
   answer a specific question.
3. Test what the docstrings and guides promise, with real input and output and
   odd values: empty, huge, nested, wrong type, and options a guide invites
   users to set. **Most serious bugs have come from this, not from reading.**
   Try each fault on the async form and on every sibling that takes the same
   input.
4. Check any focus you were given first.
5. For each concern, look for the reason it might be intended: callers, tests,
   comments, docs, history and the known work. If there is one, put it under
   **Considered**. If it is already known, leave it out.
6. Write for an agent that has never seen this code and must fix it from your
   report alone. You have already read the callers, twins and tests, so put what
   you learned under **Cause** and **Context** instead of making it search
   again. One fact per line, no long paragraphs.
   - Sketch the fix; do not build it. `bug-fix` does that. Under **Tried**, say
     honestly whether you ran it.
   - For wording, `none` is a fine answer under **Context**. Never pad.
7. File a finding in the report of the module that needs the change, if it is in
   your area. If it is not, keep it in the report you are on and list the other
   module's files. Prove it, but do not go on to review that module.
8. A concern you cannot prove goes under **Unproven**.

| Depth | Work |
|---|---|
| `light` | Read, and check names and contract |
| `standard` | Also probe edge cases and error paths |
| `deep` | Also break the code on purpose and see whether the tests notice |

Set each report to `Stage: hunted` when its module is done, and run
`findings.py check <report>` until it is clean. A module with no findings keeps
a short report.

Reply with one line per module and nothing else, adding what you could not check:

```
<module> | <finding IDs, or none>
```
