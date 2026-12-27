---
id: PERFORMANCE-0019
title: "A relative path with a query is matched slowly before it is parsed"
type: performance
severity: low
status: unverified
where: "src/endpoint/messages/addresses.py:35"
symbol: "LITERAL"
files:
  - "src/endpoint/messages/addresses.py"
  - "tests/test_messages.py"
depends: []
after: []
known_as:
  - "submission/PERF-RUN-2026-12-26/addresses/draft1"
question: ""
answer: ""
note: "Found by the independent check of PERFORMANCE-0018, which introduced it."
commits: []
duplicate_of: ""
---

## Problem

`Client.request` and `AsyncClient.request` with a relative path holding `?` or `#` spend longer in `fill_address` than before PERFORMANCE-0018. It should cost no more than the parse it falls back to.

## Evidence

Windows, Python 3.14.3, eb73933 against f0d0d80. `fill_address(ROOT_PATH, path, {}, {})` in microseconds, best of three alternating processes, by path length.

| Length | Before | After |
|---|---|---|
| 6 | 6.5 | 7.1 |
| 29 | 7.0 | 8.1 |
| 64 | 7.9 | 10.7 |
| 305 | 13.4 | 26.0 |

A full mock call with the 64-character path took 83.4 and 84.2 across the whole batch, which hides what PERFORMANCE-0013 saved.

## Cause

`LITERAL.fullmatch` reads up to the `?`, then gives back one character at a time and tries again before it fails.

## Context

The growth is linear, not quadratic. Literal paths without a query are ten times faster and must stay so. `//` alone and a path ending in `//` still have to be refused by the pattern.

## Fix

Use a possessive match: `LITERAL = re.compile(r"/(?:[^{}?#]++(?<!//))?")`. The checker compared it with the current pattern on all 97,656 strings of up to 7 characters from `/a{?` and a line break on 3.12 and 3.14, with no difference. Matching the 64-character path fell from 2.36 to 0.57. The full suite was not run with it.

## Test

Compare both patterns over short generated strings, and time a long path with a query against f0d0d80.

## Verified
