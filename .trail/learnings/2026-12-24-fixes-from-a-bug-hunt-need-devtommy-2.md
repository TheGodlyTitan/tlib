---
title: "Fixes from a bug hunt need a second agent comparing old and new behaviour, because the tests miss what they break"
author: DevTommy
date: 2026-12-24
branch: endpoint-fixes
cost: { minutes: 13, tokens: 85313 }
id: l-c8349946
scope: repo
status: active
replaces: l-d985abeb
src: agent
touches:
  - ".agents/skills/bug-fix/SKILL.md"
  - ".agents/skills/bug-fix/references/fixing.md"
  - ".agents/skills/bug-fix/references/checking.md"
  - endpoint/src/endpoint/messages/stream.py
  - endpoint/src/endpoint/messages/origins.py
---

## Decided
- A second agent compares old and new behaviour before each merge. On hunt 001, 20 findings failed their first check; 14 of them broke input that worked, while tests, lint and types passed.
- Leaving a loop over a stream's lines early closes the stream; leaving a loop over its chunks does not. The owner chose this. In the code: `iter_lines` in `endpoint/src/endpoint/messages/stream.py`.
- A body mixing a Pydantic dataclass and a msgspec struct may be refused. The owner chose this, as models of the two libraries already could not be mixed.
- Nothing hidden before may show after a change to credential hiding. When unsure, hide more. In the code: `hide_credentials` in `endpoint/src/endpoint/messages/origins.py`.

## Tried and ruled out
- Copying a report's proposed fix as it stands. In at least 6 of the 14 the fault was in the report's own code, which had passed the full suite.
- Letting a class's own type parameter default answer for any instance (adapters.generics-03, blocked): several kinds of class do not record the type they were given, so the wrong model came back with no error. Applying it only to mounted components looks safe and was not tried alone.
- Serialising a Pydantic model twice to find a NaN that became null: it refused models that choose null on purpose.

## Watch out
- `git stash` is shared by all worktrees, so agents working in parallel must not use it.
- On Windows, `findings.md` and worktree folders can be locked for a moment, probably by OneDrive. Retry the write; do not take it as a failed merge.
