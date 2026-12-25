---
title: "The model that fixes a batch of bugs is proposed by the agent and approved by the owner, not worked out by a rule"
author: DevTommy
date: 2026-12-24
branch: endpoint-002/fixes
id: l-ddb04455
scope: repo
status: active
src: agent
touches:
  - ".agents/skills/bug-hunt/scripts/areas.py"
  - ".agents/skills/bug-fix/SKILL.md"
---

## Decided

The owner set this on 2026-12-24, before the fixes of hunt endpoint-002 began. The main agent reads what a batch of fixes involves, proposes a fixer model for each batch with a reason, and the owner approves or changes the list before any fix agent starts.

Areas split up the reading for a hunt. Lanes and batches order the fixing, because they follow the files each fix changes. The two stay separate, since lanes are only known once the bugs are found.

## Tried and ruled out

Naming a fixer for each area and giving a batch the strongest one among its areas. Findings of one area land in many batches, so the recorded model often was not the one used, and most batches ended up on the strongest model whatever their difficulty.

## Watch out

The skills still describe the old rule. The agent suggested changing them after this run; the owner has not yet approved that change.

In the code: the `Fixer` column of `findings.md`, `findings.py assign`, `fixer_of` in `.agents/skills/bug-hunt/scripts/areas.py`, and step 1 of `.agents/skills/bug-fix/SKILL.md`. Until they change, ignore the fixer line that `findings.py plan` prints.
