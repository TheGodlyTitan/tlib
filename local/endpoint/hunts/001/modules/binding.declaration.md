# Module: binding.declaration

- Stage: verified
- File: endpoint/src/endpoint/binding/declaration.py

## Considered

- `declared_params` walks every mount again on each `bind` (`components/base.py`, `accepted = self.prefix.params | type(self).declared_params()`), with no cache. Measured on the example clients on 3.14: most mounts are under 15 µs, the largest is `AsyncCongress.bills` at 175 µs. That is small beside a network request. A cache keyed by class would keep generated generic subclasses alive and go stale if a class is patched.
- `Declaration.placeholders` raises `NotImplementedError` rather than using `abc`. Only `BaseOperation` and `Mount` subclass it, and both define it.
- `declared_members` uses `vars()` over the MRO, not `dir()`, so a descriptor is not run by reading it. `test_an_overridden_path_no_longer_counts` pins the override order.

Every mutation tried is in `../original/modules/binding.declaration.md`.

## Minor

- none

## Unproven

- none
