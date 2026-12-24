---
title: Proposals keep the numbered section layout the owner likes
author: DevTommy
date: 2026-12-23
branch: endpoint-restructure
cost: { minutes: 1, tokens: 1593 }
id: l-e651d4ac
scope: repo
status: active
src: agent
---

## Decided
- The owner asked for the original proposal layout back: numbered sections, a compact alignment block and a priority line under the title. They like that structure a lot, so do not simplify it away when editing the skill.
- Status stays only in the metadata, not repeated under the title as the older proposals did, so the two cannot disagree.
In the code: `.agents/skills/tlib-proposals/assets/full.md`, `.agents/skills/tlib-proposals/assets/short.md` and `.agents/skills/tlib-proposals/scripts/check_proposal.py`; models are proposals 016 to 020 in `local/endpoint/tasks/completed/`.
## Tried and ruled out
- Plain unnumbered headings such as "Current State" and "Roadmap". The owner asked for the numbers back.
## Watch out
- The checker reads headings from the templates, and it once compared statuses in the wrong letter case, which silently skipped its citation check. Run its self-check after any change to statuses or headings.
