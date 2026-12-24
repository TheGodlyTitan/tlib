---
title: "Testing a changed copy of Endpoint needs more than PYTHONPATH, or pytest checks the original"
author: DevTommy
date: 2026-12-23
branch: endpoint-restructure
cost: { minutes: 109, tokens: 249216 }
id: l-7c5efcfa
scope: repo
status: active
src: agent
touches:
  - endpoint/src/endpoint/adapters/dumping.py
  - local/endpoint/ideas.md
  - local/endpoint/issues.md
  - local/endpoint/legacy/edd.md
  - local/endpoint/legacy/finalization.md
  - local/endpoint/legacy/outline.md
  - local/endpoint/owner-todo.md
  - local/endpoint/prompts/deep-review.md
  - local/endpoint/prompts/module-review.md
  - local/endpoint/prompts/play-test.md
---

## Decided
- To test a changed copy of Endpoint, run pytest inside a full copy of the package, or name the copy in pytest's own path setting. First break the copy on purpose and check that the tests fail. In the code: `pythonpath` in `endpoint/pyproject.toml`; the flag is `-o "pythonpath=<copy>/src examples tests"`.

## Tried and ruled out
- Setting only the `PYTHONPATH` environment variable. Pytest puts its configured path first, so it silently tests the unchanged source. A copy that raised an error on import still passed all 32 tests in `tests/test_lines.py`.

## Watch out
- The mistake looks like success: every mutation seems to survive and every fix seems to pass the suite. A set of mutations of which none is caught is the sign.
- Plain scripts are not affected; `PYTHONPATH` works for those.
