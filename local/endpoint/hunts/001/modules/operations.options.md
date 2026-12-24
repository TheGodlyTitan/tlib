# Module: operations.options

- Stage: verified
- File: endpoint/src/endpoint/operations/options.py

## Considered

- It repeats the parameters of `OperationDecorator.__call__`. Python cannot derive one from the other, and `test_operation_options_match_the_general_form` holds them together.

Every mutation tried is in `../original/modules/operations.options.md`.

## Minor

- none

## Unproven

- none
