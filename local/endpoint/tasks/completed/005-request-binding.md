# 005 — Request binding

Status: implemented in the working tree, awaiting owner review.
Source: Open-Meteo.

## Problem

Some APIs take structured queries, comma lists and particular number formats.

## Existing behavior

Scalars and lists with a style. Enums and dates rendered as Python text.

## Proposed behavior

Add `spread` for a model of parameters, `encoder` for one value's text, and
correct enum and date rendering.

## Architectural responsibilities

The marker decides how a value is written. The model library validates it.

## Public interface changes

New: `Query(spread=)`, `encoder=` on markers.

## Implementation options

1. A serializer per client. 2. Settings on each marker.

## Recommended implementation

Option 2. The exception sits beside the parameter it concerns.

## Compatibility

An argument now replaces a client default of the same name.

## Testing strategy

`tests/test_declarations.py`, and the Open-Meteo requests compared pair by pair.

## Acceptance criteria

- Structured, collection, optional and encoded parameters are covered.

## Owner decision

None needed.
