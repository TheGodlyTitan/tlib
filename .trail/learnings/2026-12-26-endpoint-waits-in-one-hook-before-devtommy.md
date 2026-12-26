---
title: "Endpoint waits in one hook before sending, and a blocking call may pass its deadline by one read"
author: DevTommy
date: 2026-12-26
branch: main
cost: { minutes: 1, tokens: 3111 }
id: l-3e709911
scope: repo
status: active
src: agent
---

## Decided
- The deadline is hard for awaited calls (the engine cancels the send) and checked between body parts for blocking ones. Python cannot interrupt a blocking read, so the docs say so instead of promising it. `timeout` stays per network operation.
- One hook may wait, `before_send`. `on_request`, `on_attempt` and `on_response` stay synchronous. `on_attempt` fires per request sent, not per retry, so its time and errors are exact; `attempt` stays the same across a redirect or a 401 resend.
- Early token renewal is `needs_refresh` on the credentials, not a use of `before_send`: it has to share the lock that a 401 renewal uses.
- Refreshing a token is still not cancelled at the deadline, since a rotated refresh token could be lost.
- A file or iterator body is never retried, even a seekable one, as for multipart.

## Tried and ruled out
- Letting a hook change a request to add `traceparent`. HTTPX's own `event_hooks` already do it, and Endpoint's cache key then leaves the header out, so caching keeps working.
- A rate limiter in the core. Limits differ per API.

## Watch out
- Multipart uploads were documented as built in memory. They are not: 100 MB peaked at 1 MB.
- Clients sharing a lent HTTPX session also share its cookies unless it is given a jar that refuses them.

In the code: `engine/limits.py`, `engine/hops.py`, `transports/limited_body.py`, `transports/uploads.py`; tests in `test_limits.py`, `test_hooks.py`, `test_uploads.py`.
