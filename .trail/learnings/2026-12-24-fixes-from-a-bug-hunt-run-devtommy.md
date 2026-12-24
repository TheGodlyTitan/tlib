---
title: Fixes from a bug hunt run in parallel unless they change the same source file
author: DevTommy
date: 2026-12-24
branch: endpoint-restructure
cost: { minutes: 1, tokens: 2874 }
id: l-68067339
scope: repo
status: active
replaces: l-6d72d1d9
src: agent
touches:
  - ".agents/skills/bug-fix/SKILL.md"
  - ".agents/skills/bug-hunt/SKILL.md"
  - ".agents/skills/bug-hunt/references/standards.md"
  - ".agents/skills/bug-hunt/scripts/lanes.py"
  - ".agents/skills/bug-hunt/scripts/findings.py"
---

## Decided
- The owner wants `findings.md` to be the index and tracker people read, linking to one report per module that only agents read. In the code: `.agents/skills/bug-hunt/scripts/tracker.py` and `findings.py`.
- One agent covers an area of several modules, and writes one report per module. Grouping modules per agent is what saves tokens, not grouping them per file.
- Reports freeze once verified. After that only `findings.md` holds severity, status, dependencies, questions and answers, so the two cannot disagree.
- Findings that share a source file or a dependency are fixed in order, all others at the same time. Sharing a test file does not hold a fix back, because added tests merge by keeping both sides. In the code: `is_test` in `lanes.py`.
- Hunt 001 for endpoint was converted to this format. The reports as first written are in `local/endpoint/hunts/001/original/`.

## Tried and ruled out
- Treating a shared test file like a shared source file: on hunt 001 it chained 20 of 35 batches into one line, because many fixes add tests to the same few files.
- One report per area: a folder like `adapters` would be far too long for one file, and an interrupted run loses track of which module was done.
- Copying every finding in full into `findings.md`: too long for a person to read, and it stores each finding twice.
- A separate fixes tracker, status file and patches folder: more places that could disagree.

## Watch out
- Hunt 001 needs proposal 022 built before its fixes start, because the proposal renames classes the fixes touch. The steps are under "Before fixing" in its `findings.md`.
- In hunt 001 some test files, causes and callers were filled in by the conversion, not by the agents that hunted. A fix should confirm them first.
- Neither skill has been run on real code with agents yet. Only the scripts and git steps were tested.
