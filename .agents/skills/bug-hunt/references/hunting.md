# Hunting one area

A verifier will try to disprove every finding, so report only what you can show.

1. Copy `assets/area.md` to `<run-dir>/areas/<area>.md`. Keep `Stage: hunting`
   until the end, and save each finding as soon as it is proven.
2. Read every file in the area with its tests and callers. Read other modules
   only to answer a specific question.
3. Test what the docstrings and guides promise, with real input and output and
   odd values: empty, huge, nested, wrong type, and options a guide invites
   users to set. **Most serious bugs have come from this, not from reading.**
   If the code has a blocking and an async form, try each fault on both.
4. Check any focus you were given first.
5. For each concern, look for the reason it might be intended: callers, tests,
   comments, docs, history and the known work. If there is one, put it under
   **Considered**. If it is already known, leave it out.
6. Describe the fix; do not build it. `bug-fix` does that. Trace the cause far
   enough to name the change, its files and what callers would notice.
7. A cause in another area's code is still your finding. List that area's files.
   Prove it, but do not go on to review that area.
8. A concern you cannot prove goes under **Unproven**.

| Depth | Work |
|---|---|
| `light` | Read, and check names and contract |
| `standard` | Also probe edge cases and error paths |
| `deep` | Also break the code on purpose and see whether the tests notice |

Delete leftover template text, writing `- none` in an empty list. Set
`Stage: hunted` and run `findings.py check <report>` until it is clean.

Reply with this and nothing else, adding what you could not check:

```
<area> | <finding IDs, or none>
```
