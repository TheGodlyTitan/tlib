# Module: clients.options

- Stage: verified
- File: endpoint/src/endpoint/clients/options.py

## Considered

- `auth` and `bound` are left out. The docstring gives the reason, and `examples/scrydex` passes both itself.
- A constructor that sets `headers=` itself would collide with the same key in `options`. `examples/nws/client.py` merges into `options` first, which works.
- `transport: Any`, matching the constructor, which serves both modes.

Every mutation tried is in `../original/modules/clients.options.md`.

## Minor

- none

## Unproven

- none
