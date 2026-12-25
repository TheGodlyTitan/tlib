# Verifying an area

You did not write these reports. Try to prove the findings wrong, one report at
a time. Trust no output until you have produced it yourself.

For each unverified report, check the following.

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

Return the ID, revision, observed results, corrections and recommended
status to the coordinator. Recommend open for a confirmed problem or
rejected with proof the claim is wrong or intended. An unavailable
environment or an inconclusive run leaves it unverified. Describe the
missing check. The coordinator records the result in Verified and applies
the transition, retaining history.

For a clean deep area, challenge the recorded checks. Give any new problem
its own scratch draft and another verifier. Report repeated mistakes to
the coordinator. Leave registry writes and duplicate resolution to them.
