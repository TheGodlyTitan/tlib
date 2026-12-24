---
title: "A cookie with no domain stays on the client's own origin"
author: DevTommy
date: 2026-12-24
branch: endpoint-001/transports.sent_cookies-02
id: l-2a6cf761
scope: repo
status: active
src: agent
---

## Decided
- `strip_credentials` marks the request `is_foreign`; an HTTPX transport that made its own client then withholds only the cookies with no domain. A lent client is left alone.
- A component's `HOST` counts as the client's origin, as it does for other credentials.
- A response fetched off the origin with no cookie is now cacheable, under the same key a client without cookies uses.
## Tried and ruled out
- Popping the whole `Cookie` header: it also drops cookies whose domain names the other host, which worked before.
- Setting `Cookie: ""` in `strip_credentials`: sends an empty header and breaks tests.
- Refusing every transport class: one whose `send` is a static or class method works as a transport.
