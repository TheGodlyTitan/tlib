# Verifying an area

You did not write these reports. Try to prove the findings wrong, one report at
a time. Trust no output until you have produced it yourself.

For each finding without a verdict, stop at the first step that rejects it:

1. **Is it there?** Open the code at **Where**.
2. **Does it reproduce?** Run the evidence on each supported Python, and on the
   oldest dependencies if it touches one, and compare the output. Run a race many
   times: one pass disproves nothing. For a missed test, run the whole suite.
3. **Is it intended?** Search callers, tests, comments, docs and history for a
   reason the hunter missed.
4. **Is the severity right?** Use the two questions in `standards.md`, and check
   that the named caller really meets it.
5. **Would the fix work?** Try it in a scratch copy when it changes behavior, on
   input that works today and on the oldest dependencies. Look for a smaller or
   better placed change. A passing suite is not enough. A wrong fix does not
   reject a real problem: correct the fix.
6. **Is the question complete?** It gives today's behavior, the choices and what
   each breaks.
7. **Could someone fix it from this alone?** **Cause** names the real fault and
   not a symptom, **Context** misses no caller or twin, and **Files** is complete.

Edit the finding in place so that it reads correctly on its own. Under
**Verified**, say what you ran and what you changed. Then set the verdict, and
save before the next one:

| Verdict | When | Note |
|---|---|---|
| `confirmed` | The problem is real, however small | A warning for the fixer, or `none` |
| `rejected` | Wrong, intended or not reproducible | The reason |

"Not worth fixing" is not a verdict. Confirm it as `low`, with a question that
recommends keeping today's behavior. Never delete a finding or change an ID. Do
not judge whether another finding repeats this one: the main agent does that.

**A new problem you meet** is proved and written up at once, as `hunting.md` says,
with **Verdict** `none`. Leave that report at `Stage: hunted`: another agent will
check it.

In a report with no findings, read the code as a skeptic and check that what
**Checked** says holds.

Otherwise set `Stage: verified` on each report as you finish it. Run
`findings.py check <report>` until it is clean.

Reply with one line per module and nothing else, adding any mistake the hunter
kept making:

```
<module> | confirmed <IDs> | rejected <IDs> | new <IDs, or none>
```
