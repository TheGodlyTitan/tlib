# Module review: progress

Snapshot: commit `b8d7a13` plus the uncommitted edit to `adapters/dumping.py`,
taken 2026-12-23. Every agent reads that copy, so later edits are not covered.

## Order of work

Changed by the owner on 2026-12-23: write every module report first, then verify
them all in one sweep at the end, about five reports to a fresh agent. Combine
after that. Finished: every report is verified, and the plan is in
[021-module-review.md](../021-module-review.md).
No source code or tests change in this run.

## Baseline

| Check | Result |
|---|---|
| pytest, Python 3.14 | 2036 passed, 1 skipped |
| pytest, Python 3.12 | 2034 passed, 3 skipped |
| mypy (strict) | clean, 232 files |
| pyright | 0 errors, 0 warnings |
| ruff | clean |
| python-coding checkers | 0 errors; 15 style and 9 naming warnings, 3 docstring review items |

Run in a temporary environment with httpx2 2.18.1, pydantic 2.14.4 and msgspec
0.23.0. The workspace `.venv` lacks httpx2 and msgspec, so it cannot run the suite.

## Modules

`Used by` counts the package modules that import something from the module,
following re-exports, and names up to four of them. Tests and examples are not counted.
Status: `todo`, `in review`, `reviewed`, `done` (verified).

| Module | Lines | Used by | Status | Verdict | Findings |
|---|---|---|---|---|---|
| adapters.base | 37 | 4: adapters.registry, clients.base, clients.options, engine.runtime | done | sound | none |
| adapters.converter | 29 | 2: adapters.registry, engine.responses | done | minor changes | 1 low |
| adapters.dictionary | 42 | 0 | done | minor changes | 3 low |
| adapters.dumping | 53 | 2: adapters.pydantic, adapters.stdlib | done | minor changes | 2 low |
| adapters.fields | 126 | 5: adapters.dumping, adapters.libraries, adapters.structure, binding.resolve, ... | done | minor changes | 6 low |
| adapters.generics | 103 | 3: adapters.fields, binding.generics, operations.base | done | minor changes | 10 low |
| adapters.libraries | 92 | 5: adapters.dumping, adapters.msgspec, adapters.pydantic, adapters.registry, ... | done | minor changes | 6 low |
| adapters.mismatch | 10 | 2: adapters.stdlib, adapters.structure | done | sound | none |
| adapters.msgspec | 81 | 1: adapters.registry | done | minor changes | 8 low |
| adapters.parsing | 29 | 4: adapters.dictionary, adapters.msgspec, adapters.pydantic, adapters.stdlib | done | minor changes | 2 low |
| adapters.pydantic | 113 | 1: adapters.registry | done | needs work | 7 low |
| adapters.registry | 112 | 0 | done | minor changes | 4 low |
| adapters.stdlib | 65 | 2: adapters.registry, clients.base | done | minor changes | 3 low |
| adapters.structure | 298 | 2: adapters.dumping, adapters.stdlib | done | needs work | 3 medium, 6 low |
| auth.api_key | 56 | 0 | done | minor changes | 3 low |
| auth.base | 23 | 3: auth.renewable, clients.base, engine.runtime | done | sound | none |
| auth.basic | 45 | 0 | done | minor changes | 1 medium, 2 low |
| auth.bearer | 41 | 0 | done | minor changes | 1 low |
| auth.none | 20 | 0 | done | minor changes | 1 low |
| auth.renewable | 50 | 2: engine.hops, engine.renewal | done | sound | none |
| binding.argument | 51 | 3: binding.plan, binding.resolve, operations.arguments | done | sound | none |
| binding.declaration | 76 | 6: clients.base, components.base, mounts.mount, operations.base, ... | done | sound | none |
| binding.generics | 141 | 2: mounts.mount, operations.base | done | minor changes | 2 low |
| binding.hints | 182 | 4: binding.generics, binding.resolve, mounts.mount, operations.base | done | minor changes | 5 low |
| binding.plan | 120 | 2: binding.resolve, operations.plan | done | minor changes | 1 low |
| binding.resolve | 264 | 1: operations.base | done | minor changes | 5 low |
| cache.async_cache | 28 | 4: clients.base, clients.client, clients.options, engine.runtime | done | minor changes | 1 low |
| cache.cache | 40 | 6: cache.memory, cache.sqlite, clients.base, clients.client, ... | done | minor changes | 1 low |
| cache.keys | 34 | 1: engine.exchange | done | sound | none |
| cache.memory | 60 | 0 | done | sound | none |
| cache.sqlite | 102 | 0 | done | needs work | 1 medium, 2 low |
| clients.async_client | 176 | 1: mounts.mount | done | minor changes | 1 low |
| clients.base | 357 | 7: clients.async_client, clients.client, mounts.mount, mounts.rules, ... | done | minor changes | 7 low |
| clients.checks | 125 | 1: clients.base | done | needs work | 1 medium, 3 low |
| clients.client | 199 | 0 | done | sound | none |
| clients.options | 49 | 0 | done | sound | none |
| codecs.base | 35 | 3: clients.base, codecs.registry, engine.runtime | done | minor changes | 1 low |
| codecs.csv_codec | 59 | 1: codecs.registry | done | needs work | 3 medium, 5 low |
| codecs.form_codec | 53 | 1: codecs.registry | done | minor changes | 1 medium, 3 low |
| codecs.registry | 48 | 5: clients.base, engine.bodies, engine.failures, engine.responses, ... | done | minor changes | 2 low |
| codecs.xml_builder | 19 | 1: codecs.xml_codec | done | minor changes | 2 low |
| codecs.xml_codec | 95 | 1: codecs.registry | done | minor changes | 5 low |
| components.async_component | 95 | 7: components.async_namespace, components.async_resource, mounts.mount, operations.awaited, ... | done | sound | none |
| components.async_namespace | 16 | 0 | done | sound | none |
| components.async_resource | 15 | 0 | done | sound | none |
| components.base | 284 | 10: components.async_component, components.component, mounts.decorators, mounts.mount, ... | done | minor changes | 6 low |
| components.component | 95 | 5: components.namespace, components.resource, mounts.mount, operations.blocking, ... | done | minor changes | 1 low |
| components.namespace | 16 | 0 | done | sound | none |
| components.resource | 17 | 0 | done | sound | none |
| engine.attempts | 140 | 1: engine.exchange | done | minor changes | 1 low |
| engine.bodies | 115 | 2: engine.requests, operations.arguments | done | minor changes | 1 medium, 2 low |
| engine.call | 67 | 14: clients.base, components.base, engine.attempts, engine.drivers, ... | done | sound | none |
| engine.drivers | 77 | 6: clients.async_client, clients.client, components.async_component, components.component, ... | done | minor changes | 1 low |
| engine.entries | 44 | 1: engine.exchange | done | sound | none |
| engine.exchange | 93 | 1: engine.drivers | done | minor changes | 3 low |
| engine.failures | 93 | 3: engine.attempts, engine.responses, operations.results | done | minor changes | 2 low |
| engine.hops | 192 | 1: engine.attempts | done | minor changes | 1 medium, 4 low |
| engine.log | 10 | 4: engine.attempts, engine.exchange, engine.failures, engine.hops | done | sound | none |
| engine.observers | 33 | 3: clients.base, clients.options, engine.runtime | done | minor changes | 1 low |
| engine.parts | 74 | 1: engine.bodies | done | minor changes | 2 low |
| engine.renewal | 82 | 2: clients.base, engine.runtime | done | minor changes | 1 low |
| engine.reply | 25 | 8: engine.attempts, engine.drivers, engine.exchange, engine.hops, ... | done | sound | none |
| engine.requests | 231 | 5: clients.async_client, clients.base, clients.client, components.base, ... | done | needs work | 2 medium, 3 low |
| engine.responses | 155 | 8: clients.async_client, clients.client, components.async_component, components.component, ... | done | sound | 1 low |
| engine.runtime | 170 | 15: clients.base, components.base, engine.attempts, engine.bodies, ... | done | sound | none |
| engine.steps | 19 | 4: engine.attempts, engine.exchange, engine.hops, engine.renewal | done | sound | none |
| errors.base | 10 | 7: errors.configuration, errors.pagination, errors.request, errors.response, ... | done | sound | none |
| errors.configuration | 28 | 31: adapters.fields, adapters.libraries, adapters.registry, adapters.structure, ... | done | minor changes | 1 low |
| errors.pagination | 16 | 2: operations.base, pagination.guard | done | sound | none |
| errors.request | 26 | 19: adapters.dictionary, adapters.msgspec, adapters.pydantic, adapters.stdlib, ... | done | minor changes | 1 low |
| errors.response | 26 | 14: adapters.msgspec, adapters.parsing, adapters.pydantic, adapters.stdlib, ... | done | minor changes | 1 low |
| errors.rules | 120 | 12: clients.base, components.base, engine.attempts, engine.call, ... | done | minor changes | 2 low |
| errors.status | 198 | 5: clients.base, engine.failures, engine.runtime, errors.rules, ... | done | minor changes | 1 low |
| errors.transport | 29 | 3: engine.attempts, engine.hops, transports.httpx_messages | done | minor changes | 1 low |
| messages.addresses | 67 | 6: clients.base, clients.checks, components.base, engine.requests, ... | done | minor changes | 1 medium, 4 low |
| messages.async_stream | 106 | 10: engine.attempts, engine.drivers, engine.hops, engine.reply, ... | done | minor changes | 1 medium, 3 low |
| messages.headers | 52 | 7: clients.base, engine.requests, messages.request, messages.response, ... | done | sound | none |
| messages.lines | 67 | 2: messages.async_stream, messages.stream | done | minor changes | 3 low |
| messages.media | 26 | 10: clients.async_client, clients.client, components.async_component, components.component, ... | done | minor changes | 1 low |
| messages.method | 39 | 6: engine.exchange, engine.hops, engine.requests, messages.request, ... | done | sound | none |
| messages.options | 54 | 9: binding.resolve, clients.async_client, clients.base, clients.client, ... | done | minor changes | 3 low |
| messages.origins | 86 | 9: clients.base, clients.checks, engine.call, engine.hops, ... | done | minor changes | 2 low |
| messages.query | 188 | 9: codecs.form_codec, engine.bodies, engine.parts, engine.requests, ... | done | minor changes | 4 low (1 rejected) |
| messages.request | 129 | 20: auth.api_key, auth.base, auth.basic, auth.bearer, ... | done | minor changes | 6 low |
| messages.response | 233 | 27: auth.renewable, engine.attempts, engine.entries, engine.failures, ... | done | minor changes | 1 medium, 4 low |
| messages.result | 24 | 4: engine.responses, operations.async_paged_call, operations.paged_call, operations.pages | done | sound | none |
| messages.segments | 78 | 4: components.base, messages.template, mounts.mount, operations.arguments | done | minor changes | 4 low |
| messages.stream | 101 | 10: engine.attempts, engine.drivers, engine.hops, engine.reply, ... | done | needs work | 1 medium, 7 low |
| messages.template | 154 | 8: binding.resolve, clients.base, components.base, messages.addresses, ... | done | minor changes | 1 medium, 5 low |
| messages.text | 29 | 3: codecs.csv_codec, codecs.form_codec, messages.response | done | minor changes | 2 low |
| mounts.decorators | 100 | 0 | done | minor changes | 2 low |
| mounts.mount | 224 | 3: mounts.decorators, testing.definitions, testing.inventory | done | minor changes | 3 low |
| mounts.rules | 45 | 1: mounts.mount | done | sound | none |
| operations.arguments | 171 | 1: operations.base | done | minor changes | 3 low |
| operations.async_paged_call | 64 | 2: operations.awaited, operations.declared | done | minor changes | none |
| operations.awaited | 93 | 1: operations.declared | done | minor changes | none |
| operations.base | 421 | 5: operations.awaited, operations.blocking, operations.declared, testing.definitions, ... | done | minor changes | 5 low |
| operations.blocking | 93 | 1: operations.declared | done | minor changes | 1 low |
| operations.declarator | 36 | 1: operations.decorators | done | minor changes | 1 low |
| operations.declared | 69 | 2: operations.declarator, operations.decorators | done | sound | none |
| operations.decorators | 167 | 0 | done | sound | none |
| operations.format | 42 | 7: operations.async_paged_call, operations.awaited, operations.base, operations.blocking, ... | done | sound | none |
| operations.item_page | 22 | 2: operations.async_paged_call, operations.paged_call | done | minor changes | 1 low |
| operations.options | 30 | 1: operations.decorators | done | sound | none |
| operations.paged_call | 74 | 2: operations.blocking, operations.declared | done | minor changes | 1 medium, 3 low |
| operations.pages | 147 | 5: operations.awaited, operations.base, operations.blocking, operations.decorators, ... | done | minor changes | 3 low |
| operations.plan | 58 | 5: operations.arguments, operations.awaited, operations.base, operations.blocking, ... | done | sound | none |
| operations.results | 77 | 2: operations.awaited, operations.blocking | done | minor changes | 1 low |
| pagination.async_walk | 36 | 0 | done | minor changes | 1 low |
| pagination.guard | 50 | 4: operations.base, operations.decorators, pagination.async_walk, pagination.walk | done | sound | none |
| pagination.walk | 59 | 0 | done | minor changes | 3 low |
| params.base | 54 | 6: binding.argument, binding.resolve, params.body, params.header, ... | done | minor changes | 2 low |
| params.body | 32 | 1: binding.resolve | done | minor changes | 1 medium, 1 low |
| params.header | 23 | 0 | done | minor changes | 1 low |
| params.location | 16 | 9: binding.argument, binding.plan, binding.resolve, operations.arguments, ... | done | minor changes | 1 low |
| params.path | 19 | 1: binding.resolve | done | sound | none |
| params.query | 37 | 2: binding.resolve, operations.arguments | done | minor changes | 1 low |
| ratelimit.reading | 98 | 2: ratelimit.reset, ratelimit.tracker | done | minor changes | 1 low |
| ratelimit.reset | 52 | 0 | done | minor changes | 2 low |
| ratelimit.tracker | 57 | 0 | done | minor changes | 1 low |
| retry.budget | 56 | 1: retry.policy | done | minor changes | 3 low |
| retry.policy | 129 | 3: clients.base, clients.options, engine.runtime | done | minor changes | 3 low |
| testing.async_transport | 65 | 1: testing.manifest | done | minor changes | none |
| testing.chunks | 19 | 2: testing.async_transport, testing.transport | done | sound | none |
| testing.definitions | 55 | 0 | done | sound | none |
| testing.inventory | 106 | 0 | done | minor changes | 1 low |
| testing.manifest | 95 | 0 | done | minor changes | 1 low |
| testing.operation_info | 24 | 1: testing.inventory | done | sound | none |
| testing.recorded_call | 52 | 1: testing.router | done | sound | none |
| testing.route | 63 | 2: testing.manifest, testing.router | done | minor changes | 1 low |
| testing.router | 194 | 3: testing.async_transport, testing.manifest, testing.transport | done | needs work | 1 medium, 4 low |
| testing.transport | 60 | 1: testing.manifest | done | minor changes | 2 low |
| transports.async_httpx | 133 | 1: clients.async_client | done | minor changes | 1 low |
| transports.async_transport | 33 | 1: transports.checks | done | sound | none |
| transports.checks | 76 | 3: clients.async_client, clients.base, clients.client | done | minor changes | 1 low |
| transports.httpx | 130 | 1: clients.client | done | minor changes | 1 low |
| transports.httpx_messages | 167 | 2: transports.async_httpx, transports.httpx | done | needs work | 1 medium, 5 low |
| transports.log_filter | 61 | 2: transports.async_httpx, transports.httpx | done | sound | 1 low |
| transports.sent_cookies | 39 | 2: transports.async_httpx, transports.httpx | done | minor changes | 1 medium, 1 low |
| transports.transport | 33 | 1: transports.checks | done | sound | none |
| twin | 137 | 0 | done | minor changes | 6 low |

Skipped, because they only re-export names: 19 `__init__.py` files.
