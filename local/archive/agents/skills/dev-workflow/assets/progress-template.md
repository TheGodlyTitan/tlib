# <branch> Progress

Branch: `<exact branch>`
Base commit: `<hash>`
Approved proposal SHA-256: `<digest after defaults>`
Approved evidence SHA-256: <digest or None>
Scope tree: <approved commit and exceptions>
Pending owner questions: <questions or None>
Failed review rounds: <count>

| Phase | Name | Depends on | Tier | Status |
|-------|------|------------|------|--------|
| 1 | <name> | None | <tier> | not started |
| final | Final review | all finished or no eligible work | <tier> | not started |

Status is `not started`, `in progress`, `complete`, or `blocked`.

## Phase <n>: <name>
- Status: <status>
- Attempts: <count and outcomes, including failures>
- Blocked by: <reason and what clears it, or None>
- Worktree and temporary branch: <paths and names, or None>
- Starting commit: <hash>
- Last verified commit: <hash or None>
- Checks: <command and scope, environment, commit → result or reason unrun, evidence path>
- Usage if available: <estimate, fresh input plus output, cached input separately, overrun cause>
- Deviations: <what and why, or None>
- Open items: <items, or None>
- Tier and model per attempt: <include failed gate and reason for any increase>
- Effects on later phases: <changes, or None>
- Commit: <phase and integrated hashes, or None>
