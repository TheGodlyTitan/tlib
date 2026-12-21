# FRED — Retrospective

## Summary

The same msgspec structs built from JSON and from XML, and a CSV host that
must not see the key.

## Infrastructure Reused

- Offset pages, component `HOST` and `AUTH`

## Infrastructure Introduced

- `CSVCodec`
- `MsgspecAdapter` under test for the first time

## Infrastructure Improved

- `MsgspecAdapter` converts text to declared scalars for non-JSON bodies

## Architectural Findings

- JSON and XML differ in shape, not only syntax. A codec subclass was the right place to reconcile them.
- `HTTPStatusError.body` reads JSON only, so this example overrides it to read XML.

## Developer Experience

Good. The one awkward part is the error body.

## Regression Findings

- None.

## Proposed Improvements

- Decode error bodies through the client's codecs. Medium; [backlog](../../development/backlog.md) B-07.

## Unresolved Questions

- None.

## Next Actions

- Run the keyed operations live when a key is available.
