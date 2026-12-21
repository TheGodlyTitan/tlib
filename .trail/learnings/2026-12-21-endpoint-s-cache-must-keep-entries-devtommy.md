---
title: "Endpoint's cache must keep entries apart by credential before its first release"
author: DevTommy
date: 2026-12-21
branch: main
cost: { minutes: 4, tokens: 151175 }
id: l-eae97d78
scope: repo
status: active
src: agent
touches:
  - endpoint/src/endpoint/cache.py
---

## Decided
- The owner delegated the nine outstanding Endpoint decisions on 2026-12-21. All were accepted, five with fixes required first. In the code: `endpoint/development/progress.md` has the answers and `endpoint/development/backlog.md` B-12 to B-16 the fixes.
- The default adapter becomes the standard-library one, because a forgotten setting otherwise returns dictionaries typed as models.
## Tried and ruled out
- Making the mixed registry the default: what gets validated would vary by type without the SDK author choosing it.
## Watch out
- Revalidating by ETag is not safe across users on its own. An API that numbers ETags per user answers 304 to user B for user A's stored body. Reproduced with two clients sharing one store. In the code: `endpoint/src/endpoint/cache.py` `request_key`, `endpoint/src/endpoint/execution.py` `exchange`.
- The full test suite passes with either default adapter, so passing tests say nothing about that switch.
