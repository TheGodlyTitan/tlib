---
title: Project reports own issue status and the index is derived
author: DevTommy
date: 2026-12-25
branch: endpoint-002/fixes
id: l-f93df5ee
scope: repo
status: active
replaces: l-a4054667
src: agent
touches:
  - ".agents/skills/bug-hunt/scripts/report.py"
  - ".agents/skills/bug-hunt/scripts/lanes.py"
  - ".agents/skills/bug-hunt/SKILL.md"
  - ".agents/skills/bug-fix/SKILL.md"
---

## Decided
Each issue has one editable report under PROJECT/issues/reports. The coordinator updates its lifecycle, evidence and owner decisions together. Regenerate issues/index.md from the reports with issues.py index. Carry coverage, approval, combined results and lane handoffs in issues/hunts/HUNT-NNN.md. Archive readers preserve legacy evidence.

## Tried and ruled out
In Endpoint hunt 001, 293 module statuses disagreed with the tracker. Planning from an independently edited index or frozen module reports would revive stale work. A shared test file once chained 20 of 35 batches. In .agents/skills/bug-hunt/scripts/lanes.py serialize shared source, docs and ordering constraints, and coordinate additive test changes across lanes.

## Watch out
Historical file lists and callers need checking against the target. A reachable commit can be reverted. Confirm its effects survive before marking fixed. Reconcile actual candidate paths with the handoff, continue the last incomplete check, and return failed checks for repair. Original reports remain under local/endpoint/hunts/001/original.
