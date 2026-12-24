# Module: operations.decorators

- Stage: verified
- File: endpoint/src/endpoint/operations/decorators.py

## Considered

- `errors={}` and `headers={}` as defaults: `BaseOperation.__init__` copies both with `dict()`.
- `cast("Declarator", decorate)`: the overloads cannot be written on a local function.
- `OperationOptions` repeats the parameter list of `__call__`. `tests/test_core.py` (line 453) checks the two against each other.
- Only five method shortcuts. The docstring says any other method is named in the general form.

Every mutation tried is in `../original/modules/operations.decorators.md`.

## Minor

- none

## Unproven

- none
