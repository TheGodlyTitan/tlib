# Open-Meteo — Retrospective

## Summary

Requests that are nothing but parameters.

## Infrastructure Reused

- Query styles, aliases, component `HOST`

## Infrastructure Introduced

- `Query(spread=True)`
- `encoder=` on path, query and header parameters

## Infrastructure Improved

- Enums, dates and times render in the form APIs read
- An argument replaces a client default of the same name

## Architectural Findings

- `str(0.00001)` is `1e-05`. Default number rendering is not always right, which is what justified encoders.
- Encoding a parameter and validating a model are separate steps and stay so.

## Developer Experience

Long signatures are honest here, but ten markers in a column are heavy. A
spread model keeps related options together.

## Regression Findings

- Mapping query values now render as `name[key]`.

## Proposed Improvements

- Marker defaults for a whole operation, such as comma lists. Low; [backlog](../../development/backlog.md) B-05.

## Unresolved Questions

- None.

## Next Actions

- None.
