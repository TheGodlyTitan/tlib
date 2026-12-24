# Module: binding.argument

- Stage: verified
- File: endpoint/src/endpoint/binding/argument.py

## Considered

- `wire` is filled for a body spec, though no body name is sent. One shape for every location is simpler than a second class.
- `location` repeats `marker.location`. `plan.py`, `resolve.py` and `operations/arguments.py` read it, and it keeps the marker out of most of them.

Every mutation tried is in `../original/modules/binding.argument.md`.

## Minor

- none

## Unproven

- none
