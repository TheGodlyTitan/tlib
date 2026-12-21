# GitHub — Retrospective

## Summary

A production API in both modes, with one hand-written tree.

## Infrastructure Reused

- Bearer auth, `bind`, `paginate`, `ETag` revalidation

## Infrastructure Introduced

- `Result[T]`, for a model with its headers
- `Response.links`
- Component `HOST`
- `endpoint.twin`
- Redirects handled by the engine

## Infrastructure Improved

- An error rule may be a function, for a 403 with two meanings
- `async def` declarations are typed correctly

## Architectural Findings

- The issue log said HTTPX follows redirects and leaks credentials. HTTPX does not follow them by default, so the real gap was that redirects failed.
- Deciding a second real consumer existed ended the deferral of the twin generator.

## Developer Experience

`first` and `shape` in `api.pages` repeat what `issues.list` already knows.
Writing `async def` by instinct typed as a double coroutine, which only
pyright's output revealed.

## Regression Findings

- Congress moved to the same page walk and rate-limit reader.

## Proposed Improvements

- A page walk that infers its type from the operation. Medium; [backlog](../../development/backlog.md) B-04.

## Unresolved Questions

- None.

## Next Actions

- Watch whether a third header-paged API repeats `pages`.
