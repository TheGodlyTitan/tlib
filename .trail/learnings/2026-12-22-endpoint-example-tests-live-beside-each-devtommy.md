---
title: "Endpoint example tests live beside each example, and the httpbin tests stay with the framework"
author: DevTommy
date: 2026-12-22
branch: endpoint-restructure
cost: { minutes: 1, tokens: 26522 }
id: l-d5b4a2f1
scope: repo
status: active
src: agent
touches:
  - endpoint/tests/test_httpbin.py
  - endpoint/pyproject.toml
  - ".github/workflows/ci.yml"
---

## Decided
- Each example's tests are a package, because two examples may then hold a test file of the same name and because `stripe` and `github` share import names with real libraries. In the code: `endpoint/examples/<name>/tests/__init__.py`, so modules import as `stripe.tests.test_stripe`.
- `endpoint/tests/test_httpbin.py` stays in the main folder, because it checks the httpx2 transports over a socket and only drives them with the httpbin example.
- The helper three examples share is `endpoint/tests/captured.py`, reached through `pythonpath` in `endpoint/pyproject.toml`, so there is one copy.
- Payloads only tests read moved to `examples/<name>/tests/fixtures`. `examples/minecraft/mock_data` did not, because its README shows readers how to run offline with it.
## Tried and ruled out
- Relying on `testpaths` to keep the live checks out: it is ignored when a path is named, so `pytest endpoint` from the workspace root would collect `endpoint/live`. `norecursedirs` in `endpoint/pyproject.toml` lists `live`; naming `live` still runs it.
## Watch out
- `norecursedirs` replaces pytest's defaults, so they are repeated there.
- The oldest-version job in `.github/workflows/ci.yml` names example test files by path.
