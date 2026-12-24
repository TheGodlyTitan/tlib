# Review, decide, implement

## Review

You must not have written the proposal. Try to prove it wrong. Commands below
are `python .agents/skills/tlib-proposals/scripts/check_proposal.py`.

1. Run it on the file, then again with `--changed <file>` to list cited files
   whose contents changed since the research. For a full-form proposal, read
   `references/full-form.md`; for a short one, check that it qualifies.
2. Open every citation and rerun every count. Reproduce claimed bugs, or say
   you could not. "Done when" checks are for the implementer to run.
3. Look for cases the design cannot handle, callers and files it misses, and
   "Done when" items nothing could check. Check the goal against the request
   the Overview records, and that departures from it are stated.
4. Append:

   ```md
   ## Review
   Reviewer: <owner, or agent and date>
   Checked: <what you verified, fixed or could not check>

   - [ ] F1: <what is wrong> (`path:line`)
   - Note: <a nit that would not mislead an implementer>
   ```

5. Fix a wrong citation or count yourself and say so under `Checked`. Open a
   finding for anything else an implementer would get wrong or miss; wording
   nits are notes and block nothing.
6. With no open finding, set `reviewed`. Otherwise leave `draft` and tell
   whoever asked for the review that the author must answer the findings.

**Answering findings (author).** Change the body, not just the review, so the
proposal reads correctly on its own, then add to each finding what changed or
why it stands. Leave the boxes for a reviewer: the same one or another who did
not write it rechecks, ticks them, adds new ones to the same section and sets
`reviewed`.

A change to the design, scope or goal after `reviewed` or `approved` returns
the status to `draft`. An approval does not carry over to the new text.

## Record a decision

Only on the owner's words. Set the status and append:

```md
## Decision
<approved or rejected> by the owner, <date>. <reason, answers to open questions,
or "defaults accepted">
```

If the owner approves a `draft`, say once that it has not been reviewed, then
record the approval.

## Implement

1. Confirm the status is `approved`.
2. Run `check_proposal.py --changed <file>`. Read the diff of each file it
   lists. If a change breaks the proposal, stop, report it and change nothing.
3. Build it. Run every "Done when" check.
4. Append `## Result`: each check with its outcome, everything built
   differently from the proposal (or "Built as proposed"), and what was not run.
5. Set `complete` only if every "Done when" check passed. Otherwise leave
   `approved` and say which failed or could not run.
