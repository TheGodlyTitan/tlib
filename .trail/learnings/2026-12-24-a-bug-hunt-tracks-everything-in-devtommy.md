---
title: A bug hunt tracks everything in one findings file that links to a report per module
author: DevTommy
date: 2026-12-24
branch: endpoint-restructure
cost: { minutes: 12, tokens: 61416 }
id: l-6d72d1d9
scope: repo
status: active
replaces: l-567a8777
src: agent
touches:
  - ".agents/skills/bug-fix/SKILL.md"
  - ".agents/skills/bug-fix/references/checking.md"
  - ".agents/skills/bug-fix/references/fixing.md"
  - ".agents/skills/bug-hunt/SKILL.md"
  - ".agents/skills/bug-hunt/assets/findings.md"
  - ".agents/skills/bug-hunt/references/hunting.md"
  - ".agents/skills/bug-hunt/references/standards.md"
  - ".agents/skills/bug-hunt/references/verifying.md"
  - ".agents/skills/bug-hunt/scripts/checks.py"
---

## Decided
- The owner wants `findings.md` to be the index and tracker people read, linking to one report per module that only agents read. In the code: `.agents/skills/bug-hunt/scripts/tracker.py` and `findings.py`.
- One agent covers an area of several modules, and writes one report per module. Grouping modules per agent is what saves tokens, not grouping them per file.
- Reports freeze once verified. After that only `findings.md` holds severity, status, dependencies, questions and answers, so the two cannot disagree.
- The hunt proves each problem and describes the fix; bug-fix builds and tests it. Findings that share a file are fixed in order, all others at the same time.

## Tried and ruled out
- One report per area: a folder like `adapters` would be far too long for one file, and an interrupted run loses track of which module was done.
- Copying every finding in full into `findings.md`: too long for a person to read, and it stores each finding twice.
- A separate fixes tracker, status file and patches folder: more places that could disagree.

## Watch out
- Hunt 001 for endpoint uses the older format, so bug-fix cannot read it as it is.
- Neither skill has been run on real code with agents yet. Only the scripts and git steps were tested.
