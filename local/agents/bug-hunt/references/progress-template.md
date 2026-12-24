---
run: <name>
package: <path>
snapshot: <commit; commit any local changes first>
phase: planning | reviewing | verifying | combining | finished
updated: <YYYY-MM-DD HH:MM>
---
# <Run name>: progress

## Now
- **Next:** <the exact next action>
- **In progress:** <module or batch, and when it started, or none>
- **Blocked:** <what and why, or none>
- **Waiting on owner:** <decision and recommended default, or none>

## Phases
| Phase | Finished when | Done |
|---|---|---|
| Planning | Baseline recorded and every module listed | |
| Reviewing | Every module has a report that passes the checks | |
| Verifying | Every finding is confirmed, revised or rejected | |
| Combining | Every open finding is in the fix plan, deferred or a decision | |

## Rules for this run
- <order, limits, and anything that differs from the standard prompt>

## Baseline
Environment: <Python versions, key packages, and how to recreate it>

| Check | Command | Result |
|---|---|---|
| <check> | `<exact command>` | <result> |

## Log
- <YYYY-MM-DD>: <change to the plan, who decided it, and why>

## Resuming
1. Regenerate `status.md` from the reports and fix any problem it lists.
2. Redo any module listed under **In progress** that has no complete report.
3. Continue from **Next**.