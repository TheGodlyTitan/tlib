# 002 — Model adapters

Status: accepted 2026-12-21; implemented in the working tree.
Source: PokéAPI, JSONPlaceholder.

## Problem

An SDK should choose its model library, and one client may need several.

## Existing behavior

Adapters for dictionaries, Pydantic and an untested msgspec. Models could only
be built from JSON bytes.

## Proposed behavior

Add `StdlibAdapter` for dataclasses and `TypedDict`, `AdapterRegistry` to mix
libraries, and `convert` to build models from plain values.

## Architectural responsibilities

An adapter builds models. It never reads headers or chooses a format.

## Public interface changes

New: `StdlibAdapter`, `AdapterRegistry`, `ModelConverter`.

## Implementation options

1. One adapter per client. 2. Detect every model automatically. 3. Both, with
the registry opt-in.

## Recommended implementation

Option 3. A single adapter is faster and more predictable, and few clients mix.

## Compatibility

Malformed JSON raises `ResponseDecodingError` where it raised
`ResponseValidationError`.

## Testing strategy

One fixture through four model systems; validation differences in
`tests/test_formats.py`.

## Acceptance criteria

- All listed model systems work.
- Validation guarantees are documented.

## Owner decision

Accepted: `StdlibAdapter` is the default (B-02), and malformed JSON raises
`ResponseDecodingError`. A malformed Pydantic `Json` field inside valid JSON
is a validation error (B-15).
