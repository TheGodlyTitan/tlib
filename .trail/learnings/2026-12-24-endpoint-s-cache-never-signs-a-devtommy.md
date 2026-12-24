---
title: "Endpoint's cache never signs a request again to decide what it may store"
author: DevTommy
date: 2026-12-24
branch: endpoint-002/engine.exchange-01
id: l-8e105497
scope: repo
status: active
replaces: l-048d512e
src: agent
touches:
  - endpoint/src/endpoint/engine/exchange.py
  - endpoint/src/endpoint/engine/call.py
---

## Decided
- A response is stored, or a stored body used on a 304, only where the request as the engine last sent it, without the `If-None-Match` it added, has the key made before the call. The owner chose this for hunt endpoint-002, engine.exchange-02. In the code: `answers_key` in `endpoint/src/endpoint/engine/exchange.py`.
- So a signature that covers `If-None-Match` gets nothing from the cache: each 304 is followed by a second, plain request. The results stay right.
- The engine records that request on `Call.sent`; `Response.request` is whatever a transport chooses to set.
- Cache entries carry `ENTRY_FORMAT`. Raise it when entries written earlier could give a wrong body.
- A redirect's port is refused only where `int()` cannot read it, because HTTPX2 reads ports that way and accepts forms such as `+80` or `-1`.
## Tried and ruled out
- Signing both requests again to see whether only the signature changed, to save a request per revalidation: an auth that picks between several keys can pass that check by chance, and one user's page was then stored as another's. A changed signature and a changed key look the same from outside.
- Comparing `head.request`: a transport may leave it unset, which keeps the bug, or add a header, which ends all caching.
- `urlsplit(url).port` for the redirect port: stricter than HTTPX2.
