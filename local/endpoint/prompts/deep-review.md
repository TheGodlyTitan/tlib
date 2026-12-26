---
note: legacy - No longer works as the skill intends
---
Do a deep review of `endpoint/src/endpoint/` and record what you find in `local/tasks/endpoint/issues.md`. Do not change any other file.

Read every module closely, the way a careful maintainer would before a first public release. I want the small problems that tests, type checkers, and linters miss, as well as larger design problems and missing features.

## Before you start

- Read the project instructions, the architecture docs, and the decisions in `endpoint/development/`. Do not log settled decisions, planned work, or anything already covered by a proposal in `local/tasks/endpoint/`.
- List every module in the package. Use this list to track what you have reviewed.
- If `issues.md` already exists, add to it and continue its numbering.

## How to review

**Pass 1: one module at a time.** Read the whole file, its callers, and its tests. Write its findings before moving on. Do not skim small files.

**Pass 2: across modules.** Follow these from start to finish, in sync and async: a normal call, a failed and retried call, a paginated walk, a stream, a cached response, and a component mounted several levels deep. Look for assumptions one module makes that another does not keep.

**Pass 3: as an SDK author.** Write a few small clients in a temporary folder outside the repo, including unusual but reasonable ones. Note anything confusing, impossible, or easy to get wrong.

## What to look for

- **Silent failures:** input that is accepted and then ignored, or a mistake that surfaces far from its cause
- **Inheritance:** overridden operations, custom `__init__` methods, multiple inheritance, and state lost when an object is copied
- **Name clashes:** an API's own names colliding with Endpoint's attributes, methods, or parameters
- **Shared state:** mutable defaults, caches shared by accident, and objects that look immutable but are not
- **Inconsistency:** one name with two meanings, two names for one thing, or sync and async that differ
- **Duplication:** the same logic in two places that could drift apart
- **Interfaces:** arguments that are easy to swap, missing validation, unclear errors, and types that are too loose or wrong
- **Edge cases:** empty, `None`, zero, repeated, Unicode, very large, and concurrent input
- **Resources and security:** connections left open, credentials exposed, and untrusted data trusted
- **Performance:** repeated work on every call, but only if you can measure a real cost
- **Docs:** docstrings that are missing, outdated, or wrong
- **Missing features:** things most API clients need that Endpoint cannot do, or that force users into its internals

These recent findings show the level of detail I want. Log each one that is still true:

- `BaseComponent.declared_params` includes operations a subclass has overridden, so `bind` accepts names that do nothing.
- An API resource named `prefix` or `runtime` may clash with a component attribute.
- `lineage` includes the class itself in `__init__` but not in `attach`.
- `bind` rebuilds the object through `type(self)(...)`, which fails if a subclass has its own `__init__`.
- `SyncComponent.request` and `AsyncComponent.request` duplicate everything except the send.

## Confirm before logging

- Reproduce each bug with a short script outside the repo, and include the smallest version in the entry. If you cannot reproduce it, mark it `unconfirmed`.
- Check callers and tests first, since the problem may be handled elsewhere.
- Find where else the same mistake appears, and log it once with every location.
- Leave out personal style preferences and unlikely problems with no real effect.
- Do not pad the list. If a module is sound, say so.

## Format of `issues.md`

Start with a table: ID, title, type, severity, effort, and status. Then group the entries by severity:

### I-001: Short title

- **Type:** bug, design, security, typing, performance, docs, or missing feature
- **Severity:** high, medium, or low
- **Effort:** small, medium, or large
- **Where:** file, class, and function
- **Problem:** what happens, and who it affects
- **Evidence:** a minimal example with the actual and expected result
- **Fix:** the smallest change that solves it, and the test to add
- **Breaking:** whether the fix changes public behavior
- **Status:** open or unconfirmed

**Severity:** high means wrong results, lost data, or exposed credentials. Medium means a realistic user would hit it. Low means it is worth fixing but easy to live with.

If a fix needs a real design decision, set its status to `needs proposal` and describe the problem and options briefly. Do not write the proposal.

End the file with a **Coverage** section listing every module and its result: number of issues, sound, or not fully reviewed with the reason.

## When finished

Confirm that only `issues.md` changed. Reply with:

- The number of issues by severity and type
- The five most important, with one line on each
- Breaking fixes that should happen before the first release
- Patterns that appear in several modules
- Issues that need a proposal
- Anything you could not review