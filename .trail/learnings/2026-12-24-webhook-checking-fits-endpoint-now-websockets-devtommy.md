---
title: "Webhook checking fits Endpoint now, WebSockets wait for a real API, and hosting stays out"
author: DevTommy
date: 2026-12-24
branch: endpoint-restructure
cost: { minutes: 28, tokens: 85436 }
id: l-d8aaebcb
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
Recommendation, not yet approved by the owner: verify-and-decode webhooks in an `endpoint.ext` package now; WebSockets only once a real API needs them; never a webhook listener in Endpoint.

## Tried and ruled out
Requiring httpx2 2.6.0, the first release with WebSockets: a dropped connection hangs forever there. 2.7.0 works.

## Watch out
httpx2 wraps any exception raised inside an open socket in an ExceptionGroup, waits forever if asked to receive after a close, and its socket errors are not httpx2.HTTPError, so `translate_errors` misses them.

In the code: `local/endpoint/ideas/webhook-websocket/webhook-websocket.md`, `endpoint/src/endpoint/transports/httpx_messages.py`, `scrydex/src/scrydex/events/receiver.py`.
