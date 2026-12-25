# Hunting one area

Your brief names the area, its scope and the commands that work. A second
agent will try to disprove every finding, so report only what you can show.

Work through the area one module at a time, and save each proved issue
as a separate scratch draft. Keep a coverage note for each module.

1. Read the whole module with its tests and callers. Read other modules only to
   answer a specific question.
2. Test what the docstrings and guides promise, with real input and output and
   odd values: empty, huge, nested, wrong type, and options a guide invites
   users to set. **Most serious bugs have come from this, not from reading.**
   Check any focus in the hunt brief first.
3. When you suspect something, settle it before moving on:
   - **Prove it** on every supported Python, and on the oldest dependencies if
     it touches one. Look for the reason it might be intended: callers, tests,
     comments, docs, history. If it does not reproduce or is intended, drop it.
   - **Trace it.** Find the cause and the callers. Try related input, the async
     form, and every sibling that takes the same input.
   - **Sketch the smallest fix**, and try it on **input that works today**. What
     it would refuse or change goes in **Context**, and usually
     needs a question. Record actual checks in **Evidence**.
   - Save the draft before moving on.
4. Return checked behavior, limits and draft paths per module, even if clean.

| Depth | Work |
|---|---|
| `light` | Read, and check names and contract |
| `standard` | Also probe edge cases and error paths |
| `deep` | Also break the code on purpose and see whether the tests notice |

## Writing a draft

Use `assets/report.md` with `id: draft` and `status: unverified`. Leave
Verified empty. Write a title the owner can understand alone. Describe the
cause, callers, twins, compatibility and regression check. Include the
source revision and observed evidence. If the change belongs elsewhere,
list those project-relative files and stay within your assigned scope.
Give the coordinator a stable submission token for each draft.
