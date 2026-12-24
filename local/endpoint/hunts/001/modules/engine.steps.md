# Module: engine.steps

- Stage: verified
- File: endpoint/src/endpoint/engine/steps.py

## Considered

- `Step` and `Steps` sit in their own module. `exchange`, `attempts`, `hops` and `renewal` all type against them, so no other home avoids an import between those.
- `Steps[T]` sends and receives `Any`. Each step returns a different type, so a narrower type would need a cast at every `yield`.

Every mutation tried is in `../original/modules/engine.steps.md`.

## Minor

- none

## Unproven

- none
