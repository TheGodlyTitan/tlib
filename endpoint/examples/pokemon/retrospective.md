# PokéAPI — Retrospective

## Summary

Nested models built with the standard library alone, and one response read by
four model systems in one client.

## Infrastructure Reused

- `paginate`, `follow`, `StdlibAdapter`

## Infrastructure Introduced

- `AdapterRegistry`
- `ModelConverter`, so a model can be built from values that were not JSON

## Infrastructure Improved

- Generic, optional and union types in the standard-library builder

## Architectural Findings

- Adapters do not promise the same thing. The guarantees are now a table in the model guide rather than an assumption.
- A resource reference needs no framework feature: `resolve` is one line over `follow`.

## Developer Experience

Pleasant when wire names are valid Python names. Dataclass aliases are
wordier than Pydantic's.

## Regression Findings

- None.

## Proposed Improvements

- Typed references that know their own target. Deferred; [backlog](../../development/backlog.md) B-03.

## Unresolved Questions

- None.

## Next Actions

- Use mixed models only where an API needs them.
