# 018: HTTPX Removal Proposals

- **Priority:** medium. Cheapest before `0.1.0`, because it changes a public dependency.
- **Status:** implemented 2026-12-21, with both defaults in §5 accepted. See "Result" under Remarks.
- **Source:** `local/tasks/endpoint/owner-todo.md`, "Maybe remove httpx as a dependency?"

## Overview

Endpoint has one required dependency, `httpx`. Removing it is easy: Endpoint only
uses it inside `transports/`. The harder question is what should send requests
instead.

**Recommendation: replace `httpx` with `httpx2`, and do not write our own transport.**
`httpx2` is a fork of `httpx` 0.28.1 maintained by Pydantic, with the same public API.
In a trial on a scratch copy, 21 changed source lines were enough. All 1,096 tests that
pass today still passed, on Python 3.12 and 3.14, with `httpx` not installed.

A transport built on the standard library would leave no dependencies at all. A
prototype showed it can work, but its async calls were four times slower under load and
kept running after being cancelled. Endpoint would also have to maintain an HTTP client.

The research also found a security problem that exists today. If an application gives
Endpoint an `httpx2` session, a query-string API key is written to the log. Phase 1
fixes that case and is worth doing even if the rest is rejected.

This does not reduce the number of installed packages: it is six before and six after.
If fewer packages was the goal, read question 1 in §5 first.

### Alignment
**Goal:** Stop Endpoint depending on `httpx`, without making its clients worse.
**Done when:** `pip install endpoint` installs no `httpx`; the full suite passes without it on Python 3.12 and 3.14, at the oldest and newest supported `httpx2`; a session from the wrong library raises `ConfigurationError`; no credential reaches the log.
**Assumptions:** The owner's note gives no reason for removing `httpx`. This proposal assumes the concern is relying on a slow-moving project, not the number of packages. "Endpoint" means the `endpoint` package only, not `scrydex`.

## §1 - Current State Summary

### Where httpx is used

The boundary is sound and should stay as it is.

- Only four modules use it: `httpx.py`, `async_httpx.py`, `httpx_messages.py` and
  `log_filter.py`, all in `endpoint/src/endpoint/transports/`.
- Each imports it inside a function or for type checking only, so `import endpoint`
  does not load it. In an environment without `httpx`, `import endpoint` and
  `import endpoint.testing` both worked, and so did a client given a `MockTransport`.
- There, 1,025 tests passed with the two `httpx` test files left out. The one failure is
  the known broken README link listed in `finalization.md`.
- It is the default. A client given no transport builds one from `httpx`
  (`endpoint/src/endpoint/clients/client.py:50-52`,
  `endpoint/src/endpoint/clients/async_client.py:45-47`).

### What httpx does for Endpoint

Endpoint already does the following itself: query encoding (`complete_url` in
`httpx_messages.py`), redirects (`endpoint/src/endpoint/engine/hops.py:47-109`),
retries, deadlines and caching. `httpx` still provides:

| Job | Note |
|---|---|
| Connection pooling, blocking and async | Tests check that connections are reused and released |
| Cancelling an async call | Tested: the connection is free again at once |
| TLS and proxies | Users configure these on a session they pass in (`endpoint/docs/guides/clients.md:79-80`) |
| Multipart bodies | `Request.files` is passed through unchanged |
| Decompression | gzip is tested |
| Streaming | Both modes |

### Problems

**P1. Upstream moves slowly, and large users have left.** PyPI shows 0.28.1 on
2024-12-06 and then no stable release until 0.29.0 on 2026-11-26. Version 1.0 exists
only as development releases. The `httpx2` README gives "limited activity" as the reason
for the fork. OpenAI's and Anthropic's Python SDKs are reported to have moved to `httpx2`
in 2026. `httpx` is not abandoned, so this is a reason to plan, not an emergency.

**P2. An `httpx2` session leaks credentials today. Reproduced.** `HTTPXTransport`
accepts any object as its client. Its error handling catches `httpx` exceptions, and its
log filter is attached to the logger named `"httpx"`. An `httpx2` session uses neither:

```
INFO:httpx2:HTTP Request: GET http://127.0.0.1:55294/get?api_key=SECRETKEY "HTTP/1.1 200 OK"
```

A dropped connection also raises `httpx2.RemoteProtocolError` instead of
`TransportError`, so it is never retried: the retry loop catches only `TransportError`
(`endpoint/src/endpoint/engine/attempts.py:66`). The key also leaks when an application calls
`httpx2.alias_httpx()`, the fork's own migration helper, even if it passes no session.
This will become more common as applications move.

**P3. The supported versions are awkward.** `httpx` 0.24 and 0.25 cannot be imported on
Python 3.14, so there are two minimum versions (`endpoint/pyproject.toml:36-38`) and two
matching CI entries (`.github/workflows/ci.yml:189-198`).

### Not a problem

- **Import time.** `httpx` takes about 125 ms to import, but only when the first
  transport is built. `httpx2` was not timed.
- **`scrydex`.** It uses `httpx` directly (`scrydex/pyproject.toml:40`) and does not
  import `endpoint`, so it is unaffected. The two libraries can be installed together.

## §2 - Principle Evaluations

| Criterion | Today | Proposed | Evidence |
|---|---|---|---|
| The dependency is actively maintained | partially meets: one stable release in two years | meets: 27 stable releases from 2026-05-12 to 2026-12-07 | PyPI |
| The dependency is stable | meets: rarely changes | partially meets: seven months old and changing quickly | PyPI |
| Credentials stay out of logs | violates: P2 | meets: a wrong session is refused, and the default client logged no key | Reproduced, then re-run on the trial copy |
| Every transport failure is an Endpoint error | violates: P2 | meets: a wrong session is refused | Same |
| Async calls run concurrently and stop when cancelled | meets | meets: same design, same tests pass | `endpoint/tests/test_httpbin.py:312-326` |
| HTTP code is confined to `transports/` | meets | meets: the same four modules | §1 |
| One minimum version for every Python | violates: P3 | meets: 2.0.0 passes on 3.12 and 3.14 | Trial |
| Few third-party packages | partially meets: six | partially meets: six | Fresh installs |
| Simplicity (`AGENTS.md`, "Simplicity First") | meets | meets: no new module or abstraction | §3 |

## §3 - Proposed Upgrade

### Design

**1. Refuse a session from the wrong library (P2).** Both transport constructors check
the client they are given:

```python
if client is not None and not isinstance(client, httpx2.Client):
    raise ConfigurationError(...)
```

The async transport checks for `AsyncClient`. Phase 1 ships this against `httpx`, and
Phase 2 changes the name. Both versions were tried and broke no existing test.

**2. Replace `httpx` with `httpx2` (P1, P3, and the rest of P2).**

- In the four transport modules, change the import, the class references and the logger
  name.
- In `pyproject.toml`, `"httpx2>=2.0.0"` replaces both `httpx` lines.
- `HTTPXTransport` and `AsyncHTTPXTransport` keep their names. SDKs import them, and
  their behaviour does not change.

### What callers see

| | Change |
|---|---|
| Default clients | None in code |
| `HTTPXTransport(httpx.Client(...))` | Raises `ConfigurationError`. Use `httpx2.Client(...)` with the same arguments |
| `response.raw` and `error.__cause__` | `httpx2` objects |
| Tests using `httpx.MockTransport` | Use `httpx2.MockTransport` |
| TLS certificates | From the operating system, not the bundled `certifi` list. `SSL_CERT_FILE` and `SSL_CERT_DIR` still work |
| Default `User-Agent` | `python-httpx2/<version>` |
| Logger name | `httpx2` |

Requests, errors, retries, redirects, streams and every other public name stay the same.
No stored data changes.

### Cost

- `httpx2` is young. It pins its own `httpcore2` exactly, so the two always move
  together.
- A minimal container with no system certificates may fail TLS where `certifi` worked
  (assumption, not tested).
- Tools that patch `httpx`, such as tracing and HTTP mocking libraries, may silently miss
  Endpoint's traffic until they support `httpx2`.
- An application that uses `httpx` elsewhere will have both installed.

### Rejected alternatives

| Alternative | Why it lost |
|---|---|
| **Keep `httpx`** | Workable, and the fallback if this is rejected. It leaves P1 and P3, and an application calling `alias_httpx()` still leaks (P2). Changing after release would break users |
| **Write a transport on the standard library** | See below |
| **Ship no default transport; make it an extra** | `pip install endpoint` could not send a request, and the failure would appear when the first client is built. Every SDK would have to ask for the extra. See question 1 |
| **Support both libraries** | Error handling, logging and types would each need two versions, for a package with no released users to protect. The fork's guide also advises against mixing them in one code path |

**The standard-library option was tested, not assumed.** An 86-line prototype on
`http.client`, with threads for async, passed 61 of the 69 tests in `test_httpbin.py`
that ran against it. All 8 failures are assertions that name `httpx`: 4 expect its
exception type and 4 its log line. The problem is async:

| Measured on 12 cores, Python 3.14 | `httpx` | Prototype |
|---|---|---|
| 100 concurrent calls, 1 s each | 1.7 s | 7.1 s |
| Worker threads left after cancelling a call | 0 | 16 |

A thread cannot be cancelled, so a cancelled call keeps its connection and thread until
the server answers. A larger thread pool would fix the speed but not that. Real async
would mean writing an HTTP/1.1 client on `asyncio` streams. The prototype also has no
proxy support, pool limits or streamed decompression. Endpoint would own all of that
code, including its security fixes, to save six packages.

### Deliberate exclusions

- **`scrydex` stays on `httpx`.** It is a separate package with its own release.
- **No renamed classes and no new transport options.** Nothing in §1 needs them.
- **No HTTP/2, SSE or WebSocket support**, though `httpx2` offers them.
- **Uploads are still built in memory.** That is a documented limitation and unrelated.

## §4 - Upgrade Roadmap

Each phase works alone. Phase 1 comes first because it fixes a leak whatever is decided
about Phase 2.

### Phase 1: Refuse a foreign session

- **Goal:** A session Endpoint cannot protect is refused instead of leaking. An
  application that calls `alias_httpx()` still leaks until Phase 2.
- **Touches:** `transports/httpx.py`, `transports/async_httpx.py`,
  `tests/test_httpx_mock.py`, `CHANGELOG.md`.
- **Depends on:** None.
- **Run:** Sequential.
- **Gate:** New tests, one per mode, show that a client from another library raises
  `ConfigurationError`. The existing suite passes.
- **Breaks:** Passing an object that is not an `httpx` client, such as a hand-written
  double. Implement `SyncTransport` or `AsyncTransport` instead.

### Phase 2: Replace httpx with httpx2

- **Goal:** Endpoint no longer uses or installs `httpx`.
- **Touches:** the four transport modules; `pyproject.toml`; `tests/test_httpbin.py`
  and `tests/test_httpx_mock.py`; the `endpoint-oldest` job in
  `.github/workflows/ci.yml`; `README.md`, `CHANGELOG.md`, and the `docs/` pages that
  name `httpx`, including the table in `docs/compatibility.md`.
- **Depends on:** Phase 1, and the answers to §5.
- **Run:** Sequential.
- **Gate:** In an environment without `httpx`, the suite passes on Python 3.12 and 3.14
  with `httpx2` 2.0.0 and the newest release. `mypy` and `ruff` pass. CI's clean wheel
  install contains no `httpx`. `python -m pytest live` passes with the owner's keys,
  which is the only check of real TLS.
- **Breaks:** Callers who pass a session or use `httpx.MockTransport` change the import
  to `httpx2`. The changelog says so.

## §5 - Risks and Open Questions

### Risks

| Risk | Mitigation |
|---|---|
| `httpx2` changes behaviour in a minor release | CI tests the oldest and newest versions, as it does now. The socket tests cover the behaviour Endpoint relies on |
| `httpx2` is abandoned | Only four modules use it, so moving again is a change of the same size |
| TLS fails where system certificates are missing | Document `SSL_CERT_FILE` in `docs/guides/clients.md`. Run the live tests before release |
| The trial missed something | It ran on Windows only, over plain HTTP, with current `pydantic` and `msgspec`. CI covers Linux and their oldest versions |

### Open questions

1. **Is the goal to leave `httpx`, or to have no required dependencies?** Only you know
   why the note was written. Making the transport an extra (`endpoint[httpx2]`) is a small
   addition to Phase 2, but a plain install then cannot send requests. It is also hard to
   do later: after release, making a required dependency optional breaks users, while the
   reverse does not. **Default:** keep it required.
2. **Should this happen before `0.1.0`?** It delays a release that is nearly ready.
   Afterwards, the same change breaks anyone who passes a session. **Default:** yes, both
   phases before `0.1.0`.

## Remarks

- **Result.** Both phases are in the code. The suite gives 1,100 passed and 1 failed, the
  README link, with `httpx2` 2.0.0 and 2.18.1 on Python 3.12 and 3.14, `httpx` not
  installed. The CI pins for the oldest versions pass too. A clean wheel install contains no
  `httpx` and reached `https://pypi.org` in both modes. An application calling
  `alias_httpx()` no longer logs the key. Not run: Linux, and `python -m pytest live`,
  which needs the owner's keys.

- **How the trial was done.** On 2026-12-21, a copy of the working tree, uncommitted
  changes included, had its `httpx` names replaced. It was run with `httpx2` 2.0.0 and
  2.18.1 on Python 3.12.10 and 3.14.7. Each run gave 1,096 passed and 1 failed, the same
  as the original with `httpx` 0.29.0. The failure is the README link again. `mypy` and
  `ruff` passed. The repository's own code was not changed.
- **`finalization.md` item 1 looks fixed.** It says `str(Request)` shows a password, but
  `endpoint/src/endpoint/messages/request.py:100-101` now hides it.
- **`AGENTS.md` says `scrydex` is built on `endpoint`.** It does not import or depend on
  it yet.
- **Sources:** [httpx on PyPI](https://pypi.org/project/httpx/),
  [httpx changelog](https://github.com/encode/httpx/blob/master/CHANGELOG.md),
  [httpx2 on PyPI](https://pypi.org/project/httpx2/),
  [httpx2 repository](https://github.com/pydantic/httpx2),
  [httpx2 migration guide](https://pydantic.dev/docs/httpx2/get-started/migration/),
  [OpenAI's move](https://raw.githubusercontent.com/openai/openai-python/main/httpx2.md) and
  [Anthropic's move](https://claude.com/changelog/python-sdk-1-0). The last two were seen
  only in search results.
