# httpbin — Retrospective

## Summary

Every execution rule checked over a real socket, in both modes.

## Infrastructure Reused

- Everything

## Infrastructure Introduced

- `tests/loopback.py`, a local stand-in for httpbin
- `complete_url`, which encodes queries the same on every HTTPX

## Infrastructure Improved

- A string in a multipart body is sent as a field
- The declared dependency floors now match what was tested

## Architectural Findings

- Mocks cannot find encoding bugs. A plain multipart field was sent as a file, and `httpx` 0.24 changed `%20` inside a value; both were invisible until a server echoed them.
- `httpx` 0.24 cannot be imported on Python 3.14, and `msgspec` 0.18.3 crashes 3.12. Both were advertised.

## Developer Experience

`inspect` made each failure obvious. Header keys are lowercase, which catches
out anyone who types `ETag`.

## Regression Findings

- All earlier examples pass unchanged.

## Proposed Improvements

- Case-insensitive response headers. Done on 2026-12-21, B-09.

## Unresolved Questions

- None.

## Next Actions

- Point any new transport at these contracts.
