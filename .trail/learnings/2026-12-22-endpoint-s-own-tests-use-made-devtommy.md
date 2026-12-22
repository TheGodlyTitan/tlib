---
title: "Endpoint's own tests use made-up clients only, and the httpbin tests live with their example"
author: DevTommy
date: 2026-12-22
branch: endpoint-restructure
cost: { minutes: 91, tokens: 914723 }
id: l-a7183608
scope: repo
status: active
replaces: l-d5b4a2f1
src: agent
touches:
  - ".github/workflows/ci.yml"
  - endpoint/CHANGELOG.md
  - endpoint/README.md
  - endpoint/MANIFEST.in
  - endpoint/docs/guides/authentication.md
  - endpoint/docs/guides/clients.md
  - endpoint/docs/guides/extending.md
  - endpoint/docs/guides/models.md
  - endpoint/docs/guides/testing.md
  - endpoint/examples/congress/README.md
---

## Decided
- The owner's Stage 2 brief requires Endpoint's own tests to prove the package without any example, so a test in `endpoint/tests` never imports an example client. In the code: the made-up client is `endpoint/tests/library.py`, whose `Mode` runs one test in both the blocking and awaited clients, and the tests that drive httpbin moved to `endpoint/examples/httpbin/tests/test_httpbin.py`.
- Each example's tests are a package, because two examples may hold a test file of the same name and because `stripe` and `github` share import names with real libraries.
- Behaviour the owner has not decided is a strict expected failure in `endpoint/tests/test_undecided.py`, because a fix there changes the public interface.
- The owner chose that Endpoint's own transports keep no cookie a server sets, because the cache key cannot include one and two logins sharing a store read each other's pages. Passing an `httpx2` client is the way to keep cookies, so there is no separate option. In the code: `endpoint/src/endpoint/transports/sent_cookies.py`.
- Whether a cookie was added is read from the request HTTPX actually sent, not from the client's jar, because a default header or an event hook can add one too. In the code: `adds_cookie` in `endpoint/src/endpoint/transports/httpx_messages.py` sets `Response.cacheable`.
- Every redirect hop counts, because a cookie on the first hop can choose where the last one goes. In the code: `endpoint/src/endpoint/engine/hops.py`.
- A path value is refused, not encoded, when it or a part between slashes is empty, `.` or `..`, because a server may decode it and reach another path. In the code: `endpoint/src/endpoint/messages/segments.py`.

## Tried and ruled out
- Trusting a mutation score of 593 out of 593: an unmutated copy was failing too, because `HYPOTHESIS_DATABASE_FILE` makes current Hypothesis raise, so every mutant counted as caught. Require exit code 0 from the unmutated copy first.
- Relying on `testpaths` to keep the live checks out: it is ignored when a path is named, so `norecursedirs` in `endpoint/pyproject.toml` lists `live`.
- Treating every `LocalProtocolError` as an unsendable header: HTTP/2 also raises it for a connection that ended, which a retry can fix, so the message is checked for "header".

## Watch out
- Warnings are errors, so a test that lends a transport an `httpx2.Client` must close it, or a later, unrelated test fails with an unclosed socket.
- `norecursedirs` replaces pytest's defaults, so they are repeated there.
- A 304 to a request that carried such a cookie is asked again without the validator, within what is left of the deadline.
- Other credentials set on a client the user passes in, such as its `auth`, are still not in the cache key. `endpoint/docs/guides/reliability.md` says so.
