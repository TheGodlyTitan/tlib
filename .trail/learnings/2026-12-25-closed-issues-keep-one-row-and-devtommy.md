---
title: Closed issues keep one row and their reports are deleted
author: DevTommy
date: 2026-12-25
branch: main
cost: { minutes: 4, tokens: 36372 }
id: l-7f292dbd
scope: repo
status: active
replaces: l-f93df5ee
src: agent
touches:
  - ".agents/skills/bug-hunt/scripts/issues.py"
  - ".agents/skills/bug-hunt/references/registry.md"
  - ".agents/skills/bug-hunt/scripts/lanes.py"
  - ".agents/skills/bug-fix/SKILL.md"
---

## Decided
Each open issue has one editable report under PROJECT/issues/reports, which owns its status. The single index is split because it filled up with fixed issues. open.md holds unverified, open, blocked and deferred. closed.md holds fixed, stale, duplicate and rejected. Closed reports are deleted because git keeps them, but every closed issue keeps a row, duplicates included. Coverage, approval and lane handoffs stay in the hunt files.
In the code: issues.py PROJECT prune deletes only reports whose current text is committed. show ID prints the command that restores one.

## Tried and ruled out
Deleting closed reports with no row left. IDs are allocated from known issues, so numbers would be reused. References from open reports and hunts would fail, and a rejected claim would be reported again.
Deleting a report the moment it is marked fixed. The final check result would never reach git, and hunts do not commit.
Planning from an independently edited index or frozen module reports. In Endpoint hunt 001, 293 module statuses disagreed with the tracker.
A shared test file once chained 20 of 35 batches. Serialize shared source, docs and ordering constraints, and coordinate additive test changes across lanes.

## Watch out
closed.md is the only live record of a pruned issue and cannot be rebuilt from reports. open.md can.
A reachable commit can be reverted, so confirm its effects survive before marking fixed. Historical file lists and callers need checking against the target. Original hunt 001 reports remain under local/endpoint/hunts/001/original.
