---
title: "A bug hunt keeps one index, proves every problem on the spot, and lets agents report the same bug independently"
author: DevTommy
date: 2026-12-24
branch: endpoint-fixes
cost: { minutes: 99, tokens: 305168 }
id: l-06f1307f
scope: repo
status: active
src: agent
touches:
  - local/agents/bug-hunt-update/update.md
---

## Decided
- The owner set these rules on 2026-12-24 for the next version of the bug hunt workflow. They are an outline, not built yet.
- Every bug is a finding in one index. A problem someone notices is proved right then and joins the same hunt, so there is no second round for leftovers.
- Two agents that find the same bug both report it. Neither checks whether it was already reported; the final consolidation merges them.
- Hunts are independent: finding numbers restart in each one, and a hunt does not refer to another.
- The hunt stops once prepared, and the owner approves the areas and the models for each before any agent starts.
- A real bug the owner chooses to keep as it is gets its own status, declined. A secret that only a contrived setup can expose counts as low.

In the code: the outline is `local/agents/bug-hunt-update/update.md`; the skills it will change are `.agents/skills/bug-hunt` and `.agents/skills/bug-fix`.

## Tried and ruled out
- A separate triage hunt for unproven leads: settling the 86 left by hunt 001 took a whole second hunt, which again left 18 unproven and 32 minor entries.
- A list of minor problems beside the findings: the owner sees minor as the same as low.
- Continuing finding numbers across hunts, to keep IDs unique in commits: hunts do not interact. The outline names the hunt in the commit message instead.

## Watch out
- Fixing must follow the same rules, because most unproven leads were written down while fixing.
- Declined bugs need a line in the docs, or the next independent hunt reports them again.
