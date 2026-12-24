---
title: "No cookie of Endpoint's own HTTPX client leaves the client's origin"
author: DevTommy
date: 2026-12-24
branch: endpoint-001/transports.sent_cookies-02
id: l-4b4af2e0
scope: repo
status: active
src: agent
touches:
  - endpoint/docs/guides/authentication.md
  - endpoint/src/endpoint/messages/request.py
  - endpoint/src/endpoint/transports/async_httpx.py
  - endpoint/src/endpoint/transports/httpx.py
  - endpoint/src/endpoint/transports/httpx_messages.py
  - endpoint/src/endpoint/transports/sent_cookies.py
  - endpoint/tests/test_sessions.py
---

## Decided
- `strip_credentials` marks the request `is_foreign`; an HTTPX transport that made its own client then drops the `Cookie` header HTTPX added, whatever domain the cookies name. Only a `Cookie` the request itself names stays. A lent client is left alone.
- A component's `HOST` counts as the client's origin, as it does for other credentials.
- A response fetched off the origin with no cookie is cacheable, under the same key a client without cookies uses.
## Tried and ruled out
- Withholding only cookies with no domain: a cookie's domain ignores the port and, unless `Secure`, the scheme, and covers subdomains, so a login still reached another port, plain HTTP and subdomains.
- Setting `Cookie: ""` in `strip_credentials`: sends an empty header and breaks tests.
- Refusing every transport class: one whose `send` is a static or class method works as a transport.
## Watch out
- `stream()` builds its request apart from `send()`; test both.
