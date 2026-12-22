# Interfaces and types

## Runtime limits

Check the oldest supported version before using newer syntax or library APIs.
These are the common traps:

| Feature | Needs |
|---|---|
| `X \| Y` evaluated at runtime, `match` | 3.10 |
| `Self`, `StrEnum`, `tomllib`, `datetime.UTC`, `except*` | 3.11 |
| `type X = ...`, `def f[T]()`, nested same quotes in an f-string | 3.12 |

`from __future__ import annotations` postpones annotations only. It does not help
where a framework resolves them at import, or in runtime calls such as
`isinstance` and `cast`.

`typing_extensions` can supply a missing name, but it is a dependency. Use it only
if the project already does.

## Changing an interface

1. Find its consumers: callers, subclasses, exports, documentation, and any code
   that reads the name from a string.
2. Treat these as contract changes that need authorization when the symbol is
   public: removing or renaming a parameter, making one required or keyword-only,
   changing a default, narrowing accepted input, widening a return type, and
   raising a different exception.
3. Update exports and documentation in the same change.

## Annotations

- Accept the least the body needs, such as `Iterable` or `Mapping`. Return a
  concrete type.
- Use `Any` only where the data truly has no type yet, such as a decoded payload
  before validation.
- Show every `None` a caller can receive.
- Do not widen a type, cast or ignore to silence a checker before finding out
  whether it is right. A value of the wrong type at a boundary is a bug to fix
  where it is created.
- If an ignore is justified, limit it to one error code and give the reason.
