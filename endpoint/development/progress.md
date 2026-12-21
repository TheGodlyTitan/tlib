# Progress

Last updated: 2026-12-21

## Status

| Phase | Example | State |
|---|---|---|
| 01 | Minecraft | Complete |
| 02 | JSONPlaceholder | Complete |
| 03 | PokéAPI | Complete |
| 04 | Congress.gov | Complete; live API not called |
| 05 | GitHub | Complete |
| 06 | Open-Meteo | Complete |
| 07 | NWS and FRED | Complete; keyed FRED calls not made live |
| 08 | Stripe | Complete against fixtures; no sandbox run |
| 09 | HTTPBin | Complete |
| 10 | Release preparation | Decisions made; waiting on the release conditions |

Phases 01 to 09 were done in one pass. The core was rebuilt first from what
all the examples would need, and the examples then corrected it. The
retrospectives were written after that pass, not between phases.

## Decisions

Made on 2026-12-21 by Claude, at the owner's request, after reading the
proposals and the code and probing the behaviour. The owner may reverse any
of them. The last column names the [backlog](backlog.md) work each decision
called for.

| # | Decision | Answer | Work |
|---|---|---|---|
| 1 | Make `StdlibAdapter` the default ([002](proposals/completed/002-model-adapters/proposal.md)) | Yes | B-02, done |
| 2 | `cache=` revalidates by `ETag` ([004](proposals/completed/004-execution-engine/proposal.md)) | Yes, with entries kept apart by credential | B-12, done |
| 3 | `media_type=` rejects a mislabelled response ([006](proposals/completed/006-codecs-streaming/proposal.md)) | Yes | B-13, done |
| 4 | Pagination lives in the core ([003](proposals/completed/003-pagination/proposal.md)) | Yes, as it is | none |
| 5 | Values fixed by a mount are final ([001](proposals/completed/001-component-binding/proposal.md)) | Yes, `request()` included | B-14, done |
| 6 | Malformed JSON raises `ResponseDecodingError` ([002](proposals/completed/002-model-adapters/proposal.md)) | Yes | B-15, done |
| 7 | `follow_request` is removed ([changelog](../CHANGELOG.md)) | Yes, with no deprecation | none |
| 8 | Version and compatibility policy ([compatibility](../docs/compatibility.md)) | Yes, with CI testing the oldest versions | B-16, written; not yet run on GitHub |
| 9 | Release: name, version, publishing | `endpoint`, `0.1.0`, not yet | below |

### Why

Written before the work was done, so the defects named here are now fixed.

1. Today a method annotated `-> Card` returns a dictionary and nothing says
   so. With the default changed, all 526 tests of that day still passed, so no test pins
   the old default either. `AdapterRegistry` was the alternative: it would
   also build Pydantic and msgspec models. It loses because the guarantee
   would then vary by type without the SDK having chosen it. A Pydantic model
   under `StdlibAdapter` raises, and that error must name `ADAPTER`.
2. Caching is opt-in and never answers without asking the API. But the key
   ignores credentials. Where an API numbers `ETag`s per user, two clients
   sharing a store can both hold `"1"`; user B then gets a 304 and is handed
   user A's body. This was reproduced. The key also joins parameters
   unescaped, so `x="1&y=2"` and `x=1, y=2` share an entry.
3. The check applies only where an SDK author writes `media_type=`, and
   the alternative is a confusing error later. One defect: a declared type
   with a parameter, such as `application/json; version=1`, never matches.
4. Four examples use one loop, which meets the condition issue 10 set. The
   walk raises at its ceiling, so a truncated result is never silent.
5. A fixed value is part of what the SDK declared. `bind` and operation
   arguments respect it, but `component.request(path_params=...)` overrides it
   silently.
6. A body that does not parse is a different failure from one of the wrong
   shape. Both share `ResponseError`, so a caller can still catch either.
   One defect: valid JSON with a malformed Pydantic `Json` field is
   reported as a decoding error.
7. Nothing in the workspace calls it and nothing was published. It returned a
   signed request that skipped the engine. `follow(url, Response)` covers
   reading the reply.
8. The policy is conventional and its floors were tested by hand. CI
   installs only current versions, so the floors would drift unnoticed.
9. Publishing cannot be undone, and B-02, B-09 and B-12 to B-15 change what
   callers see. The name stays, provisionally, until PyPI accepts it.

### Directory restructure

[Proposal 000](proposals/completed/000-directory-restructure/proposal.md) was
implemented on 2026-12-21, with its three default answers. The framework is
now 18 packages, and `tests/test_layers.py` enforces their order.

### Release conditions

- B-02, B-09 and B-12 to B-16: done on 2026-12-21.
- **Open:** the changed CI workflow passes on Linux, which needs a push.
- **Open:** the owner registers the name, tags and publishes.

B-10, the live keyed calls, does not block `0.1.0`: the examples are not in
the wheel. Until it is done, those three clients are described as tested
against fixtures only.

The name `endpoint` returned 404 on PyPI on 2026-12-21. That suggests it is
free; only registering it proves it.

## Verification

Run on 2026-12-21, on Windows:

| Check | Result |
|---|---|
| `pytest`, Python 3.14.7, current dependencies | 539 passed |
| `pytest`, Python 3.14, `httpx` 0.26.0 | 539 passed |
| `pytest`, Python 3.12.10, current dependencies | 539 passed |
| `pytest`, Python 3.12.10, `httpx` 0.24.0, `pydantic` 2.4.2, `msgspec` 0.18.4 | 477 passed; Congress and one Stripe test left out, as those examples need newer model libraries |
| Branch coverage | 93% |
| `mypy` strict, framework and examples | clean |
| `pyright` | 0 errors |
| `ruff` | clean |
| Wheel built and installed alone | works without `pydantic` or `msgspec` |
| Read-only live calls: PokéAPI, GitHub, Open-Meteo, NWS, FRED CSV, JSONPlaceholder | 13 of 13 |

Not run: any call needing a key (Congress.gov, FRED's API, Stripe, writes to
GitHub), Linux or macOS, and the changed CI workflow.

## Next actions

1. Push a branch and see the CI workflow pass on Linux.
2. Owner registers the name, tags and publishes `0.1.0`.
3. Run Congress, FRED and Stripe live, with keys the owner supplies.
