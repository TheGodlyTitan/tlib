# National Weather Service — Retrospective

## Summary

One resource read as GeoJSON, JSON-LD and Atom, with the models agreeing.

## Infrastructure Reused

- Path encoders, `follow`, redirects

## Infrastructure Introduced

- Codecs per media type, and `XMLCodec`

## Infrastructure Improved

- `media_type=` now sends `Accept` and is enforced
- Text honours the charset a response declares

## Architectural Findings

- XML cannot say whether one element is a list. The SDK has to.
- Before codecs, an adapter was the only place to parse XML, which would have put content negotiation inside a model library.

## Developer Experience

The functional `TypedDict` form handles keys such as `@id`. Choosing a format
per call means giving up the model, which seems a fair trade.

## Regression Findings

- An operation whose API mislabels its body now raises. No example did.

## Proposed Improvements

- Overloads that map a format to a model. Deferred; [backlog](../../development/backlog.md) B-06.

## Unresolved Questions

- None. Strict media types were accepted on 2026-12-21.

## Next Actions

- None.
