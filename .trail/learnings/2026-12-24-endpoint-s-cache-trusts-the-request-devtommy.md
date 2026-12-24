---
title: "Endpoint's cache trusts the request the engine sent, not Response.request"
author: DevTommy
date: 2026-12-24
branch: endpoint-001/engine.exchange-01
id: l-048d512e
scope: repo
status: active
src: agent
---

## Decided
- A response is stored, or a stored body used on a 304, only where the request as the engine last sent it has the key made before the call (`answers_key`). So an answer to a different request, after a redirect or a renewal, is not cached.
- The engine records that request on `Call.sent`; `Response.request` is whatever a transport chooses to set.
- Cache entries carry `ENTRY_FORMAT`. Raise it when entries written earlier could give a wrong body.
- A redirect's port is refused only where `int()` cannot read it, because HTTPX2 reads ports that way and accepts forms such as `+80` or `-1`.
## Tried and ruled out
- Comparing `head.request`: a transport may leave it unset, which keeps the bug, or add a header, which ends all caching.
- Only dropping `If-None-Match` before comparing: a signature that covers it then costs an extra request on every revalidation.
- `urlsplit(url).port` for the redirect port: stricter than HTTPX2.
