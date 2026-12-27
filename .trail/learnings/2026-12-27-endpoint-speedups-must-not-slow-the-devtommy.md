---
title: "Endpoint speedups must not slow the one-item case, so shortcuts are chosen by size or by type id"
author: DevTommy
date: 2026-12-27
branch: endpoint-performance
id: l-6fa4c791
scope: repo
status: active
src: agent
touches:
  - endpoint/issues/closed.md
  - endpoint/issues/open.md
  - endpoint/issues/reports/PERFORMANCE-0008.md
  - endpoint/issues/reports/PERFORMANCE-0009.md
  - endpoint/issues/reports/PERFORMANCE-0010.md
  - endpoint/issues/reports/PERFORMANCE-0011.md
  - endpoint/issues/reports/PERFORMANCE-0012.md
  - endpoint/issues/reports/PERFORMANCE-0013.md
  - endpoint/issues/reports/PERFORMANCE-0014.md
  - endpoint/issues/reports/PERFORMANCE-0015.md
---

## Decided
- A speedup for large input is kept only if the one-item case is also measured. Two proposed fixes in the issue reports slowed small calls, so both were built differently.
- Matching many keywords uses a set made during the call, and only above 16 keywords. In the code: `FEW_KEYWORDS` in `endpoint/src/endpoint/binding/plan.py`.
- A type whose values need no building is recognised by its id. In the code: `UNBUILT_IDS` in `endpoint/src/endpoint/adapters/structure.py`.

## Tried and ruled out
- Storing a set of names on every binding plan, as PERFORMANCE-0015 proposed: it adds a field to each plan, and four keywords measured slower in that report.
- Comparing a type with each scalar in turn, `any(member is scalar ...)`: building a single dataclass took about 30% longer. The id lookup cut that to about 15%.

## Watch out
- Building one dataclass outside a list is still about 0.8 microseconds slower than before, the price of sharing one field plan with lists.
- A root path template made by hand with parameters loses them when joined to any path but `/`. Only the path `/` reports the missing value.
