---
title: "Endpoint sends requests through httpx2, not httpx or a home-made transport"
author: DevTommy
date: 2026-12-22
branch: endpoint-restructure
cost: { minutes: 1, tokens: 27389 }
id: l-5444dd49
scope: repo
status: active
replaces: l-78bad955
src: agent
touches:
  - endpoint/src/endpoint/transports/httpx_messages.py
---

## Decided
- The owner approved replacing httpx with httpx2, kept as a required dependency so that a plain install can send requests. In the code: `local/tasks/endpoint/completed/018-httpx-removal/proposal.md`.
- The transports refuse a session that is not httpx2's own, because its errors and its log would bypass Endpoint.
## Tried and ruled out
- A standard-library transport using threads for async. It passed every socket test that does not name httpx, but 100 concurrent calls took 7.1 s against 1.7 s, and a cancelled call keeps its thread and connection.
- Supporting both libraries. Error handling, log redaction and types would each need two versions.
## Watch out
- httpx and httpx2 share no classes or logger names, so redaction written for one does nothing for the other and query API keys get logged. In the code: `endpoint/src/endpoint/transports/log_filter.py`, `endpoint/src/endpoint/transports/httpx_messages.py`.
