# Module: mounts.rules

- Stage: verified
- File: endpoint/src/endpoint/mounts/rules.py

## Considered

- `check_mount` runs on every mount read as well as at class definition. A mixin is neither kind, so only the read can judge it (I-050, `test_a_mixin_is_judged_by_the_class_that_inherits_it`).
- A `@namespace` on a plain class passes here. `Mount.__get__` refuses it on first read.

Every mutation tried is in `../original/modules/mounts.rules.md`.

## Minor

- none

## Unproven

- none
