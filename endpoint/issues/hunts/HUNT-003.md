# HUNT-003

- Scope: All 160 Python modules under `endpoint/src/endpoint` and cross-module calls.
- Focus: Repeated runtime work. Measure identical inputs before and after isolated scratch changes.
- Snapshot: 5999c726020e3be5e4c405f155e249b5ee9c3d7b
- Phase: complete
- Approval: 2026-12-25. Owner approved three concurrent GPT-6 hunters rotating for independent verification, depths below and gaps for unavailable Python 3.13 and older dependencies.

## Baseline

Windows. Extracted git archive of endpoint at the snapshot. PYTHONPATH set to the copy's src. An intentional AssertionError in the copy's endpoint/__init__.py failed collection of tests/test_adapters.py from tests/conftest.py. Restored the file byte for byte. Run python -B -m pytest -q -p no:cacheprovider --disable-warnings --tb=short from the copied package. No live services.

The first run hit 82 fixture errors per suite because pytest could not access its default temporary directory. The results below use a different fresh --basetemp directory for every invocation.

| Windows environment | Test selection | Baseline passed / skipped | Combined passed / skipped |
|---|---|---|---|
| CPython 3.14.3 | Full package including examples | 4,223 / 1 | 4,223 / 1 |
| CPython 3.12.10 | Full package including examples | 4,202 / 22 | 4,202 / 22 |
| CPython 3.12.10, minimum dependencies | tests/ | 3,768 / 23 | 3,768 / 23 |

The first two use httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. Minimum versions were 2.0.0, 2.4.2 and 0.18.4 respectively. Pydantic 2.4.2 could not build the WireBillType schema during Congress example collection on the original snapshot. The minimum run therefore covers tests/ only. No Python 3.13 interpreter was available.

For the combined run, apply the five scratch changes described in the reports to a fresh archive. Include the obsolete-format fixture adjustment in PERFORMANCE-0007. Assume the proposed cache format for this experiment only. No production files or tests were changed in the checkout. Timings are local medians and vary with other work on the machine. The individual ratios cannot be multiplied.

## Areas

Depth applies to implementation files. Export-only modules and simple definitions receive light review.

| Area | Module | Depth | Hunter | Verifier | Stage | Checked or skipped reason |
|---|---|---|---|---|---|---|
| endpoint | __init__.py, twin.py (2) | standard | decode | calls | verified | Exports and twin rewriting. No measured request cost. |
| adapters | adapters/*.py (15) | deep | decode | calls | verified | PERFORMANCE-0010. Bypassing build_items broke test_a_validation_error_names_the_target_and_keeps_its_cause. Restored. No new evidence for broader type caches. |
| auth | auth/*.py (7) | standard | calls | models | verified | Credential handling and renewal. |
| binding | binding/*.py (7) | standard | models | decode | verified | Declaration, type resolution and argument plans. One-time reflection excluded from per-request measurements. |
| cache | cache/*.py (6) | standard | decode | calls | verified | Key ordering, expiry, contention and persistence. Entry serialization belongs to engine. |
| clients | clients/*.py (6) | standard | calls | models | verified | PERFORMANCE-0011. Compared both client modes. |
| codecs | codecs/*.py (7) | standard | decode | calls | verified | CSV quote checks affect malformed input. Removing validation would change results. Form flattening, XML and registry reviewed. |
| components | components/*.py (6) | standard | calls | models | verified | Resource and component calls. |
| engine | engine/*.py (18) | deep | calls | models | verified | PERFORMANCE-0007. Compared both modes with repeated 304 responses. |
| errors | errors/*.py (9) | standard | calls | models | verified | Error construction and mapping. |
| messages | messages/*.py (17) | standard | models | decode | verified | PERFORMANCE-0008 and PERFORMANCE-0009. Also checked streaming, headers, origin and URL handling. |
| mounts | mounts/*.py (3) | standard | models | decode | verified | Nested prefixes, resolution and fixed parameters. |
| operations | operations/*.py (17) | standard | models | decode | verified | Binding, calls, serialization, page and result iteration. |
| pagination | pagination/*.py (4) | standard | models | decode | verified | Sync and async iteration, cycles and limits. |
| params | params/*.py (7) | standard | models | decode | verified | Marker defaults and wire names. |
| ratelimit | ratelimit/*.py (4) | standard | calls | models | verified | Tracking and reset handling. |
| retry | retry/*.py (3) | standard | calls | models | verified | Budget and policy. |
| testing | testing/*.py (13) | standard | decode | calls | verified | Routing, recording, manifests and streaming. Kept mock calls in public request measurements. |
| transports | transports/*.py (9) | standard | calls | models | verified | Mock HTTPX, cookies and response conversion. |
| cross | Public client calls | deep | calls | models | verified | Mock request and cache revalidation. Public control workloads in PERFORMANCE-0010. |

### Coverage checks

Each wildcard covers every Python module in that package at the snapshot. Review, caller checks and test selections were grouped by module family. Only candidates with measurable repeated work received individual benchmarks. Mutations targeted the deep areas. Review did not cover every possible input or live network behavior.

- The decode hunter ran 843 focused tests. The verifier ran 721 adapter-related tests and another 488 covering codecs, caches, testing helpers, twin and formats. Dropping CSV quote checks would change rejection of malformed input, so it would not demonstrate equivalent performance.
- The models hunter ran 1,017 focused tests on the minimum versions with 19 skips. The verifier ran 1,036 on Python 3.14. Wide generated keyword signatures in BindingPlan.arguments remain an unmeasured lead. Revisit if profiling a client with many arguments shows membership checks matter.
- The calls hunter checked cache and execution behavior with 387 tests and ran 584 more with one skip for client and related behavior. Forcing read_entry to miss broke test_a_stored_body_is_used_only_after_a_304 and test_an_entry_gives_back_the_response_without_its_cookies. The verifier independently forced misses and saw four selected execution cases fail. Both modes returned the expected replacement bytes after a subsequent 200. The cache reader ran twice with caching enabled and zero times without it. Mutations were isolated and restored.

## Lanes

| ID | Branch | Candidates | Last check | Next action |
|---|---|---|---|---|
| PERFORMANCE-0007 | scratch | engine/entries.py and cache fixture | Independent reproduction | Resolve cache format before landing |
| PERFORMANCE-0008 | scratch | messages/query.py | Independent reproduction | Recheck tiny inputs |
| PERFORMANCE-0009 | scratch | messages/template.py | Independent reproduction | Prioritize only for large templates |
| PERFORMANCE-0010 | scratch | adapters/structure.py | Independent reproduction | Check all conversion rules in a future fix |
| PERFORMANCE-0011 | scratch | clients/base.py | Independent reproduction | Keep validation of caller paths |

## Findings

Five low-severity performance reports. Each report contains the benchmark, proposed change, and independent verification. The following are individual Python 3.14.3 measurements.

| Report | Workload | Before | After |
|---|---|---:|---:|
| [PERFORMANCE-0010](../reports/PERFORMANCE-0010.md) | Mock Client.request, 10,000 integers as list[Any], independent run | 17.47 ms | 1.67 ms |
| [PERFORMANCE-0007](../reports/PERFORMANCE-0007.md) | Revalidate 1 MiB cache entry, synchronous mock 304 | 5.85 ms | 0.63 ms |
| [PERFORMANCE-0008](../reports/PERFORMANCE-0008.md) | RequestOptions, 128 strings | 107.89 µs | 10.89 µs |
| [PERFORMANCE-0009](../reports/PERFORMANCE-0009.md) | Parse 1,024 distinct placeholders | 12.09 ms | 0.39 ms |
| [PERFORMANCE-0011](../reports/PERFORMANCE-0011.md) | Client.url_for, fixed root | 16.51 µs | 9.60 µs |

No duplicate or rejected submissions. PERFORMANCE-0004 already short-circuits scalar dispatch. PERFORMANCE-0010 avoids calling it per element and building the diagnostic path. PERFORMANCE-0009 and PERFORMANCE-0011 both touch template processing but have separate causes. There is no required dependency or preferred patch order.

The large list is the strongest evidence of a tenfold improvement in a complete mock request. Dataclass and one-element controls did not establish a similar gain. The long template stresses an unusual declaration. Small parameter dictionaries sometimes got slower. Network time is excluded.

## Questions

- [PERFORMANCE-0007](../reports/PERFORMANCE-0007.md) concerns cache compatibility across versions. The owner's instruction was “Leave the decision pending”.
