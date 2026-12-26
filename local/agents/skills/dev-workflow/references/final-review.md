# Final Review

A fresh reviewer reads only the final roadmap entry from the proposal,
the progress evidence and the base-to-head diff. The orchestrator binds
the integrated head and supplies the §1 baseline, exact "Done when" and
any verified appendix. Follow the same tier and dispatch rules.
Verify the branch and reviewed commit. Keep pending edits out of the evidence.
Never patch code or commit.

1. Independently check every "Done when" item and run each distinct required
   §1 gate once per environment on the reviewed commit, including project
   tests, lint and CI checks. Compare outcomes with the measured baseline.
   Record actual environments, hosted results for this commit and pending
   jobs. Only label checks outside the agreed requirements `Optional: `.
   Give reasons for unrun checks. Never trigger a destructive action.
2. Write `report.md` from `assets/report-template.md`. Name missing evidence,
   who can resolve it and any owner decisions. Choose one status.
   - `blocked` when progress requires intervention.
   - `partial` for verified work with requirements outstanding.
   - `complete` only when every approved outcome is demonstrated and every
     required check passed on the reviewed commit.
3. Verify from the repo root using the loaded skill directory.

```
python "<skill>/scripts/verify_report.py" ".local/branches/<folder>/report.md"
```

Return the path, status, failed or unrun checks and decisions to the
orchestrator. For an in-scope review failure the orchestrator adds a fix
phase and requests fresh review. Stop after two failed rounds or when no
work is eligible. Preserve exhausted retries and pending owner decisions.
The orchestrator gives the owner the return details and a summary of at
most three sentences. Only the owner merges.

## Report rules

- Lead with the outcome. No diary of the session.
- Name exact files, commands, and results.
- Separate what was verified from what was assumed or not tested.
- State deviations from the proposal, and why.
- No secrets, tokens, keys, or `.env` values.
- Keep every required section. Write `None.` if there is nothing to say.
- Aim for under 80 lines. The limit is 150.

A passing script shows the report has the right form, not that it is true.
Reread each claim against the diff and command output. Never weaken the script
or invent content to get a pass.
