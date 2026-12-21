# JSONPlaceholder — Retrospective

## Summary

Real HTTP with the least API. Posts moved from dictionaries to dataclasses.

## Infrastructure Reused

- Operations, mock transport, inherited collections

## Infrastructure Introduced

- `StdlibAdapter`, which builds dataclasses with aliases
- `request()`, which closes the imperative criterion

## Infrastructure Improved

- `with JSONPlaceholder() as api` now keeps its type; it was the base `Client`

## Architectural Findings

- `DictAdapter` ignores annotations, so a client that forgets `ADAPTER` returns dictionaries typed as models.
- A subclass may not narrow an inherited `list` signature. pyright reported seven such errors the README claimed were zero.

## Developer Experience

The best measure of overhead: a model, a signature and a client. Forgetting
`ADAPTER` is the easiest mistake to make.

## Regression Findings

- `posts` changed from dictionaries to dataclasses, and `patch` became `update`.

## Proposed Improvements

- Make the default adapter honour annotations. Done on 2026-12-21, B-02.

## Unresolved Questions

- None. `StdlibAdapter` became the default on 2026-12-21.

## Next Actions

- None.
