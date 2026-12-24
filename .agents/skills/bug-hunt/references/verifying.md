# Verifying an area

You did not write these reports. Finish one before starting the next. Try to prove its findings wrong. Trust no output
until you have produced it yourself.

For each finding, stop at the first step that rejects it:

1. **Is it there?** Open the code at **Where**.
2. **Does it reproduce?** Run the evidence on each supported Python version you
   have, and compare the output. Run a race many times: one pass disproves
   nothing. For a missed test, run the whole suite.
3. **Is it intended or known?** Search callers, tests, docs, history and the
   known work for a reason the hunter missed.
4. **Is it worth fixing?** If not, move it to **Minor** and delete the finding.
   Do not let true but trivial findings through.
5. **Is the severity right?** Check the named caller really meets it.
6. **Would the fix work?** Look for input that works today and would break, and
   for a smaller or better placed change. Try it in a scratch copy when it
   changes behavior, on input that works today. A passing suite is not enough. A
   wrong fix does not reject a real problem: correct the fix.
7. **Could someone fix it from this alone?** Check that **Cause** names the real
   fault and not a symptom, that **Context** misses no caller or twin, and that
   **Files** and **Question** are complete.

Edit the finding in place so that it reads correctly on its own, and save after
each one. Under **Verified**, say what you ran and what you changed. Set:

| Status | When | Note |
|---|---|---|
| `open` | The problem is real | `none` |
| `rejected` | Wrong, intended, known or not reproducible | The reason |
| `duplicate` | Another finding in the area has the same cause | `Repeats <ID>` |

Never change an ID. If you find a new problem, put it under **Unproven** with
its evidence, since nobody would verify it.

In a report with no findings, read the code as a skeptic and check that the
reasons under **Considered** hold.

Set `Stage: verified` on each report as you finish it, and run `findings.py check <report>` until it is clean.

Reply with one line per module and nothing else, adding any mistake the hunter kept making:

```
<module> | open <IDs> | rejected <IDs> | duplicate <IDs> | new <one line, or none>
```
