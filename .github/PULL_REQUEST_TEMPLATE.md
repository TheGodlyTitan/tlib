## What this changes

## Why

Link the issue if there is one.

## Checklist

The four things `CONTRIBUTING.md` expects of a change:

- [ ] **A test, at the right tier.** The right tier is the one that can
      prove it without the network, if such a tier exists.
- [ ] **Type annotations.** `mypy` is clean.
- [ ] **`ruff check src tests examples`** is clean.
- [ ] **A `CHANGELOG.md` entry**, under *Unreleased*, if a caller would
      notice this.

And three the project will not merge without:

- [ ] **No credential anywhere** — not in a message, a log, an exception, a
      fixture, a test or a commit.
- [ ] **No new runtime dependency**, or a reason below for the fourth.
- [ ] **No hand-edited fixture.** Entries in `tests/fixtures/responses/`
      are written by a capture run and nothing else. A hand-edited fixture
      is a test passing against fiction. The one exception is
      `tests/fixtures/invalid/`, which is labelled synthetic in each file.

## Did you run the live tier?

**You should not have.** Live tests are skipped *and* blocked without
`--live`, and CI holds no credentials. If this change needs live
verification, say so here and the maintainer will run it and report what it
cost.

## Does this change a settled decision?

The package name, the Python floor, strict enums and which endpoints v1.0
ships are settled, and are not relitigated per pull request. If this change
depends on one of them moving, open an issue about the decision first — it
will be answered with the reasoning behind it, which is recorded.
