# Distribution

Everything between a working package and a published one: the repository,
packaging, versioning, tests and the documents a user reads.

## Names

| Property | Value |
|---|---|
| PyPI distribution | `scrydex.py` |
| Python import | `scrydex` |
| Repository | `scrydex.py` |
| License | MIT |

```bash
pip install scrydex.py
```

```python
import scrydex
```

Recorded as D-3 in the [specification](../SPEC.md). `README.md` and
`pyproject.toml` were corrected to `scrydex.py` in stage 2.

## Repository

| Path | Purpose |
|---|---|
| `README.md` | Overview, install, quick start, disclaimer |
| `LICENSE` | MIT |
| `CONTRIBUTING.md` | How to contribute, and what is expected of a change |
| `CHANGELOG.md` | One entry per release |
| `pyproject.toml` | Metadata, dependencies, build and packaging |
| `.github/workflows/` | Lint, type-check and test on push |
| `.github/ISSUE_TEMPLATE/` | Bug and feature templates |
| `.github/PULL_REQUEST_TEMPLATE.md` | Checklist for a change |
| `guide/` | The user documentation |
| `examples/` | One runnable example per capability |
| `src/scrydex/` | The package |
| `tests/` | The suite and the fixture corpus, per [testing.md](testing.md) |
| `scripts/` | The capture, harvest and probe tooling |

Not in the repository: `.env`, the cache database, the virtual environment,
and **`docs/`** — this directory. The design documentation is the
maintainer's working surface and is kept private; what a user reads is
`guide/`, and what a contributor reads is `CONTRIBUTING.md`. Settled at the
release as Open Question 27 of [the roadmap](../roadmap.md#open-questions),
in the same decision that put `scripts/` in: a contributor cannot be told
to run `python scripts/capture.py` by a document and then not have the file.

### Contribution

Open source and contributable is a project goal, which means the repository
has to answer a newcomer's questions without them asking:

- What the project is for, and what it deliberately does not do.
- How to set up a development environment and run the tests.
- What a game namespace consists of, so a contributor can add one by
  following the Pokémon one.
- What is expected of a pull request: tests, type annotations, a changelog
  entry, and no new dependency without a reason.
- Which decisions are settled. The recorded decisions in the
  [specification](../SPEC.md) exist so they are not relitigated per pull
  request.

Adding a game should be the easiest contribution in the project. If it is
not, the shared infrastructure is wrong.

### Disclaimer

Required in the README and the documentation:

> This is an independently developed, unofficial Python SDK for the Scrydex
> API. It is not affiliated with, endorsed by, or maintained by Scrydex.

Before the repository is public, confirm the API terms on redistribution of
API-derived data, branding, and use of the Scrydex name by an unofficial
client.

## Packaging

`pyproject.toml` holds everything: metadata, dependencies, build backend and
the package declaration. There is no `setup.py`.

| Dependency | Why |
|---|---|
| `httpx` | Async HTTP |
| `pydantic` v2 | Models and configuration |
| `platformdirs` | OS cache directory |
| `aiosqlite` | Awaited SQLite, so a read does not stall the loop |

`aiosqlite` is a thin wrapper over the standard library's `sqlite3`, which
it runs on a worker thread per connection; the SQL, the schema and the
file format are stdlib's throughout.

Optional extras: `python-dotenv` for `.env` loading.

Development dependencies: `pytest`, a linter and a type checker, and
`mkdocs` if the documentation is published as a site. The suite runs
`async def` tests through a hook in `tests/conftest.py` rather than
`pytest-asyncio`.

Every dependency has to justify itself. Four runtime dependencies for an
SDK is already the ceiling, not the starting point.

`pyproject.toml` declares the package to setuptools as of stage 2, and
`pip install -e .` works.

## Versioning

Semantic versioning, with the public API defined as everything exported from
a module's `__all__`.

| Change | Bump |
|---|---|
| Removing or renaming an exported name | major |
| Changing a method signature incompatibly | major |
| Changing what a method returns | major |
| A new game, client, resource or model | minor |
| A new optional argument with a default | minor |
| A new enum member | minor |
| A bug fix, or an internal change | patch |
| A new cache schema version | patch, the cache rebuilds itself |

Rules:

- Nothing is removed without a deprecation warning in a release that still
  supports it.
- Pre-1.0 versions carry no compatibility promise, which is the window in
  which the hard decisions get made.
- A release that breaks an import gets a migration note in the changelog,
  not just a version number.
- An added enum member is a minor bump, not a patch, because strict
  validation means a caller matching exhaustively can be affected.

## Testing

Owned by [testing.md](testing.md): the tiers, the fixture corpus, the
coverage gate for v1.0, and the capture and drift runs that are the only
things permitted to spend credits.

Two points that belong to the repository rather than the suite:

- CI runs `pytest` with no credentials and no network. Live tests are never
  part of a pull request check, because a contributor must not be able to
  spend credits that are not theirs, and a fork has none of its own.
- The fixture corpus is committed. Those responses were paid for, and
  losing them means paying again.

## Documentation

Needed before v1.0 is published. This directory covers the design; these
are for users and live in `guide/`, which is in the repository while `docs/`
is not.

| Document | Purpose |
|---|---|
| Getting started | Install, credentials, a first request |
| Authentication | Keys, team IDs, environment configuration |
| API reference | Every public class, method, model and exception |
| Cache guide | Tiers, TTLs, location, clearing |
| Usage guide | Plans, credits, enforcement, reports, limitations |
| Error handling | The hierarchy, and what to do with each |
| Examples | One per capability, runnable |
| Migration notes | Breaking changes, per release |
| Vision guide | When the Vision client exists — **deferred past v1.0** |

Documentation is written alongside the code, not collected at the end. A
feature without its user-facing documentation is not finished.
