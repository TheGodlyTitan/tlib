---
title: "Endpoint's own tests use made-up clients only, and the httpbin tests live with their example"
author: DevTommy
date: 2026-12-22
branch: endpoint-restructure
cost: { minutes: 69, tokens: 761694 }
id: l-a7183608
scope: repo
status: active
replaces: l-d5b4a2f1
src: agent
touches:
  - ".github/workflows/ci.yml"
  - endpoint/CHANGELOG.md
  - endpoint/README.md
---

## Decided
- The owner's Stage 2 brief requires Endpoint's own tests to prove the package without any example, so a test in `endpoint/tests` never imports an example client. In the code: the made-up client is `endpoint/tests/library.py`, whose `Mode` runs one test in both the blocking and awaited clients, and the tests that drive httpbin moved to `endpoint/examples/httpbin/tests/test_httpbin.py`.
- Each example's tests are a package, because two examples may hold a test file of the same name and because `stripe` and `github` share import names with real libraries.
- Behaviour the owner has not decided is a strict expected failure in `endpoint/tests/test_undecided.py`, because a fix there changes the public interface.
## Tried and ruled out
- Trusting a mutation score of 593 out of 593: an unmutated copy was failing too, because `HYPOTHESIS_DATABASE_FILE` makes current Hypothesis raise, so every mutant counted as caught. Require exit code 0 from the unmutated copy first.
- Relying on `testpaths` to keep the live checks out: it is ignored when a path is named, so `norecursedirs` in `endpoint/pyproject.toml` lists `live`.
## Watch out
- Warnings are errors, so a test that lends a transport an `httpx2.Client` must close it, or a later, unrelated test fails with an unclosed socket.
- `norecursedirs` replaces pytest's defaults, so they are repeated there.
