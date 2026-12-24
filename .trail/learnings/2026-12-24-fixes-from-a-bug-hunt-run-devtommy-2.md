---
title: Fixes from a bug hunt run in parallel unless they change the same source file
author: DevTommy
date: 2026-12-24
branch: endpoint-fixes
cost: { minutes: 26, tokens: 170626 }
id: l-a4054667
scope: repo
status: active
replaces: l-68067339
src: agent
touches:
  - ".agents/skills/bug-fix/SKILL.md"
  - ".agents/skills/bug-hunt/SKILL.md"
  - ".agents/skills/bug-hunt/references/standards.md"
  - ".agents/skills/bug-hunt/scripts/lanes.py"
  - ".agents/skills/bug-hunt/scripts/findings.py"
  - endpoint/src/endpoint/adapters/structure.py
  - endpoint/src/endpoint/adapters/stdlib.py
  - endpoint/src/endpoint/adapters/pydantic.py
  - endpoint/src/endpoint/adapters/msgspec.py
  - endpoint/src/endpoint/components/base.py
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
- In hunt 001 some test files, causes and callers were filled in by the conversion, not by the agents that hunted. A fix should confirm them first.
- bug-fix has run once, on hunt 001. The current bug-hunt skill has not run: that hunt used an older process and was converted.
- Each adapter turns its library's errors into Endpoint's own, so the same raw error can escape from one after it is fixed in another. Deep nesting needed four separate fixes (adapters.stdlib-02, dictionary-02, pydantic-06, msgspec-03). A failing `__post_init__` was fixed for `StdlibAdapter` (adapters.structure-05) and still escapes the Pydantic and msgspec ones (U-34 in `local/endpoint/hunts/001/remaining.md`).
- The same gap exists between clients and components: a bad port is refused in a client's host but not in a component's `HOST` (U-23).
