# Versions and compatibility

> Proposed policy. It takes effect when the owner approves a release.

## Versioning

Endpoint follows semantic versioning. Before 1.0, a minor release may
break the public interface and the changelog says how to migrate. A patch
release never does.

The public interface is what `endpoint.__all__` and `endpoint.testing`
export, and the protocols in [Extending](guides/extending.md). Anything
else may change at any time.

From 1.0, a removal is first deprecated for one minor release, with a
`DeprecationWarning` naming the replacement.

## Supported versions

| | Supported | Tested on 2026-12-21 |
|---|---|---|
| Python | 3.12 and later | 3.12.10, 3.14.7 |
| `httpx` | 0.24 and later; 0.26 on Python 3.14 | 0.24.0, 0.26.0, 0.29.0 |
| `pydantic` | 2.4.2 and later | 2.4.2, 2.10.0, 2.14.4 |
| `msgspec` | 0.18.4 and later | 0.18.4, 0.22.0, 0.23.0 |

`httpx` 0.24 and 0.25 need an `httpcore` that cannot be imported on Python
3.14. The Congress example needs `pydantic` 2.10 for its `type` aliases
and the Stripe example `msgspec` 0.22 for its generic struct; the `dev`
extra asks for those. A Python version is dropped only in a minor release, after its own
end of life.

## Release steps

1. Run every check in the README, on the oldest and newest Python.
2. Update `CHANGELOG.md` and the version in `pyproject.toml`.
3. `python -m build`, then install the wheel in a clean environment.
4. The owner approves, tags and publishes.
