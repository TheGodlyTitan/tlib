# Module: components.async_resource

- Stage: verified
- File: endpoint/src/endpoint/components/async_resource.py

## Considered

- `ModelT` is never read. It tells a reader what the component is about, as `components/__init__.py` says. A shared generic base uses its own parameter, which `binding.generics` fills.
- The class is the same as its namespace but for where it mounts. `check_mount` needs the two to be distinct types.

Every mutation tried is in `../original/modules/components.async_resource.md`.

## Minor

- none

## Unproven

- none
