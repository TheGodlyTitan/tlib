---
title: The owner approves fixer models per batch
author: DevTommy
date: 2026-12-25
branch: endpoint-002/fixes
id: l-ed3d8370
scope: repo
status: active
replaces: l-ddb04455
src: agent
touches:
  - ".agents/skills/bug-fix/SKILL.md"
  - ".agents/skills/bug-fix/references/project-fix.md"
---

## Decided
In .agents/skills/bug-fix/SKILL.md the coordinator proposes a model and reason per batch and gets owner approval before dispatch. Preserve approved assignments on resume. The fixing lanes follow actual file overlap and issue ordering. Hunting areas describe coverage.

## Tried and ruled out
Choosing the strongest model from all areas in a batch overassigned expensive models because an area can feed several different batches with different checks.

## Watch out
Use issues.py plan to recover work and store model choices with the handoff. The historical Fixer column describes the old workflow and does not authorize dispatch.
