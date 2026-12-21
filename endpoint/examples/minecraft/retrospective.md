# Minecraft — Retrospective

## Summary

The fictional API set the component hierarchy. It now also covers a streamed
download and a cursor walk.

## Infrastructure Reused

- Client, namespace, resource and operation
- `bind`, multipart bodies, `from_manifest`

## Infrastructure Introduced

- `AsyncStream` and `Stream`, for `worlds.export`
- `paginate_async`, for `servers.pages`

## Infrastructure Improved

- Parent `ERRORS` and `AUTH` reach nested resources ([007](../../development/proposals/completed/007-error-resolution/proposal.md))

## Architectural Findings

- A fictional API agrees with its author. It never exposed ignored options, redirects, formats or real HTTP; later examples did.
- The docs said a parent's error map covered its children. It did not, and no test noticed.

## Developer Experience

Binding a server once and working inside it reads well. The hand-written
blocking tree covers only part of the API, which is what duplication costs.

## Regression Findings

- Existing calls that pass every path parameter still work.
- A string in a multipart body is now a field and not a file.

## Proposed Improvements

- Generate the blocking tree with `endpoint.twin`. Low; [backlog](../../development/backlog.md) B-01.

## Unresolved Questions

- None.

## Next Actions

- Leave the client as the regression baseline.
