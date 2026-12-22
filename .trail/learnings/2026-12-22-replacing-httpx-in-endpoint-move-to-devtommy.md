---
title: "Replacing httpx in Endpoint: move to httpx2, not to a home-made transport"
author: DevTommy
date: 2026-12-22
branch: endpoint-restructure
cost: { minutes: 1, tokens: 2352 }
id: l-78bad955
scope: repo
status: active
src: agent
touches:
  - endpoint/src/endpoint/transports/httpx_messages.py
---

## Decided
- Proposed, awaiting the owner: replace httpx with httpx2, after first refusing sessions from another library. In the code: `local/tasks/endpoint/018-httpx-removal/proposal.md`.
- Renaming httpx to httpx2 in the transports and socket tests is enough: a trial copy kept the whole suite passing on Python 3.12 and 3.14, with httpx2 2.0.0 and 2.18.1.
## Tried and ruled out
- A standard-library transport using threads for async. It passed every socket test that does not name httpx, but 100 concurrent calls took 7.1 s against 1.7 s, and a cancelled call keeps its thread and connection.
## Watch out
- httpx and httpx2 share no classes or logger names. Error handling and log redaction written for one do nothing for a session from the other, so query API keys get logged. `httpx2.alias_httpx()` changes the logger name too. In the code: `endpoint/src/endpoint/transports/log_filter.py`, `endpoint/src/endpoint/transports/httpx_messages.py`.
