---
run: <NNN>
package: <path>
reviewed_commit: <hash>
updated: <YYYY-MM-DD>
---
# Findings: run <NNN>

**Open:** <n> high, <n> medium, <n> low. **Decisions waiting:** <n>.

## Index
Every finding once, sorted by severity, then ID.

| ID | Bug | Severity | Fix in | Phase or status | Report |
|---|---|---|---|---|---|
| <module>-01 | <what goes wrong> | medium | <module> | 1 | [report](modules/<module>.md) |

## Decisions
Fill in **Owner's answer**. A blank answer means the finding is not fixed.

| ID | Question | Recommended | Owner's answer |
|---|---|---|---|
| <ID> | <question> | <default, and why> | |

## Phases
Each phase leaves the tests passing.

| Phase | Goal | Finding IDs | Files | Depends on | Checks | Model tier |
|---|---|---|---|---|---|---|
| 1 | <goal> | <IDs> | <files> | none | <commands> | <low, middle or high> |

**Merged and conflicting fixes:** <which findings share a fix, what was chosen
and why, or none>

## Closed
| ID | Reason: rejected, duplicate or covered by |
|---|---|

## Not verified
Not fixed until checked.

| ID | Why |
|---|---|

## Deferred
| ID | Why |
|---|---|

## Minor
Real but not worth a finding. Not fixed.

- <module>-M1: <problem>

## Unproven
- <module>: <concern, and what would settle it>