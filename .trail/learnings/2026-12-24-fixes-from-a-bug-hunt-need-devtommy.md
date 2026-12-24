---
title: "Fixes from a bug hunt need a second agent comparing old and new behaviour, because the tests miss what they break"
author: DevTommy
date: 2026-12-24
branch: endpoint-restructure
cost: { minutes: 109, tokens: 583113 }
id: l-d985abeb
scope: repo
status: active
src: agent
touches:
  - endpoint/CHANGELOG.md
  - endpoint/README.md
  - endpoint/docs/architecture.md
  - endpoint/docs/execution.md
  - endpoint/docs/getting-started.md
  - endpoint/docs/guides/clients.md
  - endpoint/docs/guides/components.md
  - endpoint/docs/guides/errors.md
  - endpoint/docs/operations.md
  - endpoint/docs/reference.md
---

## Decided
- A second agent compares old and new behaviour on many inputs before each batch is merged. Of the first 84 fixes checked on hunt 001, 12 failed, mostly by breaking unusual input that worked, while every test, lint and type check passed.
- Leaving a loop over a stream's lines early closes the stream; leaving a loop over its chunks does not. The owner chose this on 2026-12-23. In the code: `iter_lines` in `endpoint/src/endpoint/messages/stream.py`.
- A body that mixes a Pydantic dataclass and a msgspec struct may be refused. The owner chose this, as models of the two libraries already could not be mixed.
- Code that hides credentials follows one rule: nothing hidden before may show after. When unsure, hide more. In the code: `hide_credentials` in `endpoint/src/endpoint/messages/origins.py`.

## Tried and ruled out
- Copying the fix proposed in a hunt report as it stands: several of them dropped checks or exposed text that was hidden.
- Letting a class's own type parameter default answer for any instance (adapters.generics-03, blocked): structs, slotted and frozen dataclasses, and dataclasses decoded by Pydantic or msgspec do not record the type they were given, so a link was followed into the wrong model with no error. Applying the default only to mounted components looks safe and was not tried alone.
- Serialising a Pydantic model twice to find a NaN that became null: it refused models whose JSON serializer chooses null on purpose.

## Watch out
- `git stash` is shared by all worktrees, so agents working in parallel must not use it in the owner's repository.
- `test_a_slow_answer_times_out_and_is_repeated` can fail when several test runs share the machine. Rerun it alone before blaming a change.
- On Windows, `findings.md` and worktree folders can be locked for a moment, probably by OneDrive. Retry the write; do not take it as a failed merge.
