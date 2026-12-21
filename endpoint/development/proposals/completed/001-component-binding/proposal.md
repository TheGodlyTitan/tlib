# 001 — Component binding

Status: accepted 2026-12-21; implemented in the working tree.
Source: Minecraft, Congress.gov.

## Problem

One component must serve several mounts, some with values already fixed.

## Existing behavior

`bind` accepted only the mount path's own placeholders. A value fixed by a
mount could be overridden, although the docs said otherwise.

## Proposed behavior

`bind` accepts any placeholder at or beneath the component. A value fixed by a
mount cannot change. An operation omits parameters a binding fills.

## Architectural responsibilities

The mount fixes values, the component carries them, the operation asks for the
rest.

## Public interface changes

`bind` takes more names. Rebinding a fixed name raises `DefinitionError`.

## Implementation options

1. Last binding wins. 2. Fixed values win silently. 3. A conflict raises.

## Recommended implementation

Option 3. A silent winner would send a request the caller did not ask for.

## Compatibility

Code that overrode a fixed value now raises.

## Testing strategy

`tests/test_declarations.py`; the Congress composition tests.

## Acceptance criteria

- Fixed, bound and partial values work and stay isolated.
- Existing direct calls are unchanged.

## Owner decision

Accepted: fixed values are final. `request()` respects them too since B-14.
