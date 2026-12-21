# Congress.gov — Retrospective

## Summary

One bills component is now reached fully addressed, partly bound, and fixed to
a Congress and type.

## Infrastructure Reused

- `follow`, API-key auth, client query defaults

## Infrastructure Introduced

- `paginate_async`, replacing the example's own loop
- `RateLimitTracker`, moved into the framework from this example

## Infrastructure Improved

- A mount's fixed values can no longer be rebound
- `bind` accepts a placeholder declared beneath the component

## Architectural Findings

- Decorators or descriptors: both. The decorator reads the signature and the descriptor carries the type.
- Inherited path parameters: an operation declares one only if a caller may pass it.
- Static against dynamic: static wins, and a conflicting `bind` raises.
- Several mounts stay isolated because every read builds a new component.
- Plans were cached by path alone, so two clients could share an error map.

## Developer Experience

`house_bills.retrieve(1)` is what the API should always have looked like.
`search` became `list` to match every other example.

## Regression Findings

- `bills.search` and its siblings are renamed.
- A repeated next link stops at once, not at the page ceiling.

## Proposed Improvements

- Move the models to msgspec, as the roadmap suggests. Rejected: Pydantic works here and msgspec is covered by two other examples.

## Unresolved Questions

- None.

## Next Actions

- Run against the live API when a key is available.
