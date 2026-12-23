# Module review: progress

Snapshot: commit `b8d7a13` plus the uncommitted edit to `adapters/dumping.py`,
taken 2026-12-23. Every agent reads that copy, so later edits are not covered.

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
| adapters.base | 37 | 4: adapters.registry, clients.base, clients.options, engine.runtime | todo | | |
| adapters.converter | 29 | 2: adapters.registry, engine.responses | todo | | |
| adapters.dictionary | 42 | 0 | todo | | |
| adapters.dumping | 53 | 2: adapters.pydantic, adapters.stdlib | todo | | |
| adapters.fields | 126 | 5: adapters.dumping, adapters.libraries, adapters.structure, binding.resolve, ... | todo | | |
| adapters.generics | 103 | 3: adapters.fields, binding.generics, operations.base | todo | | |
| adapters.libraries | 92 | 5: adapters.dumping, adapters.msgspec, adapters.pydantic, adapters.registry, ... | todo | | |
| adapters.mismatch | 10 | 2: adapters.stdlib, adapters.structure | todo | | |
| adapters.msgspec | 81 | 1: adapters.registry | todo | | |
| adapters.parsing | 29 | 4: adapters.dictionary, adapters.msgspec, adapters.pydantic, adapters.stdlib | todo | | |
| adapters.pydantic | 113 | 1: adapters.registry | todo | | |
| adapters.registry | 112 | 0 | todo | | |
| adapters.stdlib | 65 | 2: adapters.registry, clients.base | todo | | |
| adapters.structure | 298 | 2: adapters.dumping, adapters.stdlib | in review (trial: complex) | | |
| auth.api_key | 56 | 0 | todo | | |
| auth.base | 23 | 3: auth.renewable, clients.base, engine.runtime | todo | | |
| auth.basic | 45 | 0 | todo | | |
| auth.bearer | 41 | 0 | todo | | |
| auth.none | 20 | 0 | todo | | |
| auth.renewable | 50 | 2: engine.hops, engine.renewal | todo | | |
| binding.argument | 51 | 3: binding.plan, binding.resolve, operations.arguments | todo | | |
| binding.declaration | 76 | 6: clients.base, components.base, mounts.mount, operations.base, ... | todo | | |
| binding.generics | 141 | 2: mounts.mount, operations.base | todo | | |
| binding.hints | 182 | 4: binding.generics, binding.resolve, mounts.mount, operations.base | todo | | |
| binding.plan | 120 | 2: binding.resolve, operations.plan | todo | | |
| binding.resolve | 264 | 1: operations.base | todo | | |
| cache.async_cache | 28 | 4: clients.base, clients.client, clients.options, engine.runtime | todo | | |
| cache.cache | 40 | 6: cache.memory, cache.sqlite, clients.base, clients.client, ... | todo | | |
| cache.keys | 34 | 1: engine.exchange | todo | | |
| cache.memory | 60 | 0 | todo | | |
| cache.sqlite | 102 | 0 | todo | | |
| clients.async_client | 176 | 1: mounts.mount | todo | | |
| clients.base | 357 | 7: clients.async_client, clients.client, mounts.mount, mounts.rules, ... | todo | | |
| clients.checks | 125 | 1: clients.base | todo | | |
| clients.client | 199 | 0 | todo | | |
| clients.options | 49 | 0 | todo | | |
| codecs.base | 35 | 3: clients.base, codecs.registry, engine.runtime | todo | | |
| codecs.csv_codec | 59 | 1: codecs.registry | todo | | |
| codecs.form_codec | 53 | 1: codecs.registry | todo | | |
| codecs.registry | 48 | 5: clients.base, engine.bodies, engine.failures, engine.responses, ... | todo | | |
| codecs.xml_builder | 19 | 1: codecs.xml_codec | todo | | |
| codecs.xml_codec | 95 | 1: codecs.registry | todo | | |
| components.async_component | 95 | 7: components.async_namespace, components.async_resource, mounts.mount, operations.awaited, ... | todo | | |
| components.async_namespace | 16 | 0 | todo | | |
| components.async_resource | 15 | 0 | todo | | |
| components.base | 284 | 10: components.async_component, components.component, mounts.decorators, mounts.mount, ... | todo | | |
| components.component | 95 | 5: components.namespace, components.resource, mounts.mount, operations.blocking, ... | todo | | |
| components.namespace | 16 | 0 | todo | | |
| components.resource | 17 | 0 | todo | | |
| engine.attempts | 140 | 1: engine.exchange | todo | | |
| engine.bodies | 115 | 2: engine.requests, operations.arguments | todo | | |
| engine.call | 67 | 14: clients.base, components.base, engine.attempts, engine.drivers, ... | todo | | |
| engine.drivers | 77 | 6: clients.async_client, clients.client, components.async_component, components.component, ... | todo | | |
| engine.entries | 44 | 1: engine.exchange | todo | | |
| engine.exchange | 93 | 1: engine.drivers | todo | | |
| engine.failures | 93 | 3: engine.attempts, engine.responses, operations.results | todo | | |
| engine.hops | 192 | 1: engine.attempts | todo | | |
| engine.log | 10 | 4: engine.attempts, engine.exchange, engine.failures, engine.hops | todo | | |
| engine.observers | 33 | 3: clients.base, clients.options, engine.runtime | todo | | |
| engine.parts | 74 | 1: engine.bodies | todo | | |
| engine.renewal | 82 | 2: clients.base, engine.runtime | todo | | |
| engine.reply | 25 | 8: engine.attempts, engine.drivers, engine.exchange, engine.hops, ... | todo | | |
| engine.requests | 231 | 5: clients.async_client, clients.base, clients.client, components.base, ... | todo | | |
| engine.responses | 155 | 8: clients.async_client, clients.client, components.async_component, components.component, ... | todo | | |
| engine.runtime | 170 | 15: clients.base, components.base, engine.attempts, engine.bodies, ... | todo | | |
| engine.steps | 19 | 4: engine.attempts, engine.exchange, engine.hops, engine.renewal | todo | | |
| errors.base | 10 | 7: errors.configuration, errors.pagination, errors.request, errors.response, ... | todo | | |
| errors.configuration | 28 | 31: adapters.fields, adapters.libraries, adapters.registry, adapters.structure, ... | todo | | |
| errors.pagination | 16 | 2: operations.base, pagination.guard | todo | | |
| errors.request | 26 | 19: adapters.dictionary, adapters.msgspec, adapters.pydantic, adapters.stdlib, ... | todo | | |
| errors.response | 26 | 14: adapters.msgspec, adapters.parsing, adapters.pydantic, adapters.stdlib, ... | todo | | |
| errors.rules | 120 | 12: clients.base, components.base, engine.attempts, engine.call, ... | todo | | |
| errors.status | 198 | 5: clients.base, engine.failures, engine.runtime, errors.rules, ... | todo | | |
| errors.transport | 29 | 3: engine.attempts, engine.hops, transports.httpx_messages | todo | | |
| messages.addresses | 67 | 6: clients.base, clients.checks, components.base, engine.requests, ... | todo | | |
| messages.async_stream | 106 | 10: engine.attempts, engine.drivers, engine.hops, engine.reply, ... | todo | | |
| messages.headers | 52 | 7: clients.base, engine.requests, messages.request, messages.response, ... | todo | | |
| messages.lines | 67 | 2: messages.async_stream, messages.stream | in review (trial: small) | | |
| messages.media | 26 | 10: clients.async_client, clients.client, components.async_component, components.component, ... | todo | | |
| messages.method | 39 | 6: engine.exchange, engine.hops, engine.requests, messages.request, ... | todo | | |
| messages.options | 54 | 9: binding.resolve, clients.async_client, clients.base, clients.client, ... | todo | | |
| messages.origins | 86 | 9: clients.base, clients.checks, engine.call, engine.hops, ... | todo | | |
| messages.query | 188 | 9: codecs.form_codec, engine.bodies, engine.parts, engine.requests, ... | todo | | |
| messages.request | 129 | 20: auth.api_key, auth.base, auth.basic, auth.bearer, ... | todo | | |
| messages.response | 233 | 27: auth.renewable, engine.attempts, engine.entries, engine.failures, ... | in review (trial: central) | | |
| messages.result | 24 | 4: engine.responses, operations.async_paged_call, operations.paged_call, operations.pages | todo | | |
| messages.segments | 78 | 4: components.base, messages.template, mounts.mount, operations.arguments | todo | | |
| messages.stream | 101 | 10: engine.attempts, engine.drivers, engine.hops, engine.reply, ... | todo | | |
| messages.template | 154 | 8: binding.resolve, clients.base, components.base, messages.addresses, ... | todo | | |
| messages.text | 29 | 3: codecs.csv_codec, codecs.form_codec, messages.response | todo | | |
| mounts.decorators | 100 | 0 | todo | | |
| mounts.mount | 224 | 3: mounts.decorators, testing.definitions, testing.inventory | todo | | |
| mounts.rules | 45 | 1: mounts.mount | todo | | |
| operations.arguments | 171 | 1: operations.base | todo | | |
| operations.async_paged_call | 64 | 2: operations.awaited, operations.declared | todo | | |
| operations.awaited | 93 | 1: operations.declared | todo | | |
| operations.base | 421 | 5: operations.awaited, operations.blocking, operations.declared, testing.definitions, ... | todo | | |
| operations.blocking | 93 | 1: operations.declared | todo | | |
| operations.declarator | 36 | 1: operations.decorators | todo | | |
| operations.declared | 69 | 2: operations.declarator, operations.decorators | todo | | |
| operations.decorators | 167 | 0 | todo | | |
| operations.format | 42 | 7: operations.async_paged_call, operations.awaited, operations.base, operations.blocking, ... | todo | | |
| operations.item_page | 22 | 2: operations.async_paged_call, operations.paged_call | todo | | |
| operations.options | 30 | 1: operations.decorators | todo | | |
| operations.paged_call | 74 | 2: operations.blocking, operations.declared | todo | | |
| operations.pages | 147 | 5: operations.awaited, operations.base, operations.blocking, operations.decorators, ... | todo | | |
| operations.plan | 58 | 5: operations.arguments, operations.awaited, operations.base, operations.blocking, ... | todo | | |
| operations.results | 77 | 2: operations.awaited, operations.blocking | todo | | |
| pagination.async_walk | 36 | 0 | todo | | |
| pagination.guard | 50 | 4: operations.base, operations.decorators, pagination.async_walk, pagination.walk | todo | | |
| pagination.walk | 59 | 0 | todo | | |
| params.base | 54 | 6: binding.argument, binding.resolve, params.body, params.header, ... | todo | | |
| params.body | 32 | 1: binding.resolve | todo | | |
| params.header | 23 | 0 | todo | | |
| params.location | 16 | 9: binding.argument, binding.plan, binding.resolve, operations.arguments, ... | todo | | |
| params.path | 19 | 1: binding.resolve | todo | | |
| params.query | 37 | 2: binding.resolve, operations.arguments | todo | | |
| ratelimit.reading | 98 | 2: ratelimit.reset, ratelimit.tracker | todo | | |
| ratelimit.reset | 52 | 0 | todo | | |
| ratelimit.tracker | 57 | 0 | todo | | |
| retry.budget | 56 | 1: retry.policy | todo | | |
| retry.policy | 129 | 3: clients.base, clients.options, engine.runtime | todo | | |
| testing.async_transport | 65 | 1: testing.manifest | todo | | |
| testing.chunks | 19 | 2: testing.async_transport, testing.transport | todo | | |
| testing.definitions | 55 | 0 | todo | | |
| testing.inventory | 106 | 0 | todo | | |
| testing.manifest | 95 | 0 | todo | | |
| testing.operation_info | 24 | 1: testing.inventory | todo | | |
| testing.recorded_call | 52 | 1: testing.router | todo | | |
| testing.route | 63 | 2: testing.manifest, testing.router | todo | | |
| testing.router | 194 | 3: testing.async_transport, testing.manifest, testing.transport | todo | | |
| testing.transport | 60 | 1: testing.manifest | todo | | |
| transports.async_httpx | 133 | 1: clients.async_client | todo | | |
| transports.async_transport | 33 | 1: transports.checks | todo | | |
| transports.checks | 76 | 3: clients.async_client, clients.base, clients.client | todo | | |
| transports.httpx | 130 | 1: clients.client | todo | | |
| transports.httpx_messages | 167 | 2: transports.async_httpx, transports.httpx | todo | | |
| transports.log_filter | 61 | 2: transports.async_httpx, transports.httpx | todo | | |
| transports.sent_cookies | 39 | 2: transports.async_httpx, transports.httpx | todo | | |
| transports.transport | 33 | 1: transports.checks | todo | | |
| twin | 137 | 0 | todo | | |

Skipped, because they only re-export names: 19 `__init__.py` files.
