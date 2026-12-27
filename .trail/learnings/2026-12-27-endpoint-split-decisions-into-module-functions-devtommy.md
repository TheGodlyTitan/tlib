---
title: "Endpoint: split decisions into module functions, and test them apart from a whole call"
author: DevTommy
date: 2026-12-27
branch: main
cost: { minutes: 23, tokens: 517006 }
id: l-1fe99b38
scope: repo
status: active
src: agent
touches:
  - endpoint/src/endpoint/engine/hops.py
  - endpoint/src/endpoint/engine/exchange.py
---

## Decided
Decisions inside long functions (whether to retry, whether a 401 is worth renewing for, how an HTTPX refusal is blamed, how client defaults merge) are functions of their own with focused tests. The owner asked for testability first. This replaces an earlier review's choice to leave the retry decision and the client's setting checks inline because extracting them only added lines.

## Tried and ruled out
Helpers as methods on mounts, adapters, operations or clients: they become public names, and on clients and components they also reserve a name in every SDK. The recorded public interface fails on them.

## Watch out
A 401 after a redirect has to be judged by the request of that hop, not by the call's first request: a 303 turns an upload that cannot be sent again into a GET that can. The whole suite passed with this wrong until a test was added.
On Python 3.14 the coverage run can fail at random with a leaked RecursionError; it is the measuring core, not the change (TEST-0117).

In the code: endpoint/src/endpoint/engine/hops.py (is_refused), engine/attempts.py (retry_delay), clients/checks.py, tests/test_engine_rules.py, tests/test_declaration_rules.py, tests/test_message_rules.py; COVERAGE_CORE=ctrace avoids the random failure.
