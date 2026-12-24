# Module: components.async_component

- Stage: verified
- File: endpoint/src/endpoint/components/async_component.py

## Considered

- The survivors are one test gap with the blocking class. components.component-01 owns it, and its test runs both modes.
- `request` repeats the blocking class. Known: components are written per mode (I-034).

Every mutation tried is in `../original/modules/components.async_component.md`.

## Minor

- none

## Unproven

- none
