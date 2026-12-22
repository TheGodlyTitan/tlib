# Final review of <branch>

Work from <repo root>. Read <skill>/references/final-review.md,
<records>/proposal.md and <records>/progress.md. Review <base>..<head>.

## Tasks
1. Check each approved outcome and required gate independently.
   <List Done when items, commands, environments and hosted checks.>
2. Write only <records>/report.md using <skill>/assets/report-template.md.
   Run `python "<skill>/scripts/verify_report.py" "<records>/report.md"`.
   Never patch code or commit.

## Stop and return `blocked` if
An assumption proves false, the goal, scope or "Done when" would change,
or an action is destructive or hard to undo. Return the decision to the
orchestrator, who pauses the run and asks the owner.

## Return to the orchestrator
- Report path and status (complete, partial or blocked)
- Failed or unrun checks, missing evidence and who can resolve it
- Decisions needed from the owner, or None
