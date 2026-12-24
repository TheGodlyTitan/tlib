# Module: operations.format

- Stage: verified
- File: endpoint/src/endpoint/operations/format.py

## Considered

- `model: type[T]` makes mypy refuse `Format(..., Dog | Cat)`, though `response=` takes a union. No caller lists a union format, and `Any` would lose the type `.using` returns. PEP 747 is the real answer (see I-054).
- `frozen=True` is needed: a `Format` is a key in `others`.

Every mutation tried is in `../original/modules/operations.format.md`.

## Minor

- none

## Unproven

- none
