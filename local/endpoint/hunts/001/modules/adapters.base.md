# Module: adapters.base

- Stage: verified
- File: endpoint/src/endpoint/adapters/base.py

## Considered

- `@runtime_checkable` is not used by the package. It is kept: `ModelConverter` needs it for `isinstance`, and the other protocols in the package carry it too. Removing it would break a user's `isinstance` check for no gain.
- `convert` is not part of this protocol. `ModelConverter` holds it on purpose, because only a non-JSON body needs it (`converter.py` docstring; `test_an_adapter_without_convert_is_named`).
- `docs/guides/extending.md` says `encode` returns `bytes` unchanged, and this docstring does not. The engine never passes `bytes` to `adapter.encode` (`encode_body` returns them first), so an adapter written from the docstring works.
- The docstrings do not say what `decode` does with empty content or a `None` target. The engine returns early for both (`decode_body`), so an adapter author never receives them from it.
- `Any` for `target` and `value`: a target can be any type form, and `list[X]` or a union is not a `type`.
- errors.configuration-E1 (now adapters.registry-01) is about `adapters.registry`, not this module. No entry in `elsewhere.md` is about `adapters.base`.

Every mutation tried is in `../original/modules/adapters.base.md`.

## Minor

- none

## Unproven

- none
