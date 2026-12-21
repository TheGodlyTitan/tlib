# Archive

Superseded material, kept because it records how the design was reached.
Nothing here is maintained and nothing imports it.

## `legacy-notes/`

The pre-implementation design notes, thirteen documents. `overview.md`
carries the error hierarchy `src/endpoint/errors.py` implements, and
`hosts-urls-and-endpoints.md` remains the most thorough survey of URL
handling in the project — most of it deliberately unimplemented, per
`ISSUES.md` issue 11.

They disagree with each other and with the built code in places. Where
they do, the code and `docs/` win.

## `sketches/`

Competing designs written before the direction was chosen.

| Sketch | What it proposed | Outcome |
|---|---|---|
| `client-imperative.py` | Constructor injection, `_bind`/`_child` at runtime | Not taken. Kept as the fallback if the descriptor typing had failed |
| `client-declarative.py` | `@resource`/`@scope` decorators | Taken, as `@namespace`/`@resource` |
| `namespace-classbody.py` | Components as class-body instances | Not taken; descriptors replaced it |
| `minecraft-usage/` | The first usage sketch for the fictional API | Superseded by `examples/minecraft/client.py` |
| `models/smart.py` | Runtime sniffing of pydantic/msgspec/dataclass | Not taken. An SDK names its adapter in one line |
| `models/basic.py`, `models/adapter.py` | Explicit adapters and their protocol | Taken, as `src/endpoint/adapters.py` |
| `cache/memory.py`, `cache/sqlite.py` | The response-cache protocol and stores | Taken, as `src/endpoint/cache.py` |
| `cache/postgres.py`, `cache/django.py` | Third-party cache adapters | Kept as documentation: both satisfy `Cache` structurally, with no inheritance |
