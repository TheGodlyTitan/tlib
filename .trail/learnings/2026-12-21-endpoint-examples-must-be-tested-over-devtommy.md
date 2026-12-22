---
title: Endpoint examples must be tested over a real socket and at the oldest supported versions
author: DevTommy
date: 2026-12-21
branch: main
cost: { minutes: 49, tokens: 857005 }
id: l-48d49a4b
scope: repo
status: active
src: agent
touches:
  - endpoint/src/endpoint/transport.py
  - endpoint/pyproject.toml
  - AGENTS.md
  - endpoint/development/roadmap.md
  - endpoint/src/endpoint/operations.py
  - endpoint/src/endpoint/binding.py
  - endpoint/src/endpoint/pipeline.py
---

## Decided
- Check every HTTP rule against a loopback server as well as the mock transport. In the code: `endpoint/tests/loopback.py`, `endpoint/tests/test_httpbin.py`. Mocks compare what Endpoint meant to send, so they passed while a plain multipart field went out as a file and `httpx` 0.24 changed `%20` inside a query value.
- Encode query strings in `endpoint/src/endpoint/transport.py` (`complete_url`) and do not pass `params=` to httpx, because httpx releases disagree on values holding a percent sign.
- Follow redirects in `endpoint/src/endpoint/execution.py`, not in httpx, so credentials can be dropped at the first other origin.
## Tried and ruled out
- `httpx` 0.24 and 0.25 on Python 3.14: their `httpcore` raises AttributeError on import. The floor in `endpoint/pyproject.toml` is split by Python version for this reason.
- `msgspec` 0.18.3 on Python 3.12.10: it crashes the interpreter. 0.18.4 works.
## Watch out
- httpx does not follow redirects by default. An older issue entry said it did and leaked credentials; that premise was wrong.
- Run pyright with `--pythonpath` naming an interpreter that has msgspec, or it reports false errors on struct options.
