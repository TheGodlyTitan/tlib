---
id: CONTRACT-0046
title: "The module docstring says a template is parsed only once"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/template.py:3-4"
symbol: ""
files:
  - "src/endpoint/messages/template.py"
depends: []
after: []
known_as:
  - "HUNT-001/messages.template-04"
question: ""
answer: ""
note: ""
commits:
  - "ab6e2e4a9023b6a82b7701993e92ef32eccc36c9"
duplicate_of: ""
---

## Problem

It says a template is parsed once when a component is declared. `Mount.__get__` parses the mount path on each access, and `url_for` parses each `request` path on each call. A reader would think parse cost does not matter.

## Evidence

`mounts/mount.py`, `Mount.template` calls `PathTemplate.parse(self.declared)` or `child.path_template()`, which parses `PATH`. `messages/addresses.py` line 56 parses `path`. `parse` takes about 2 us of a 10 us mount access.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/template.py:2-5`:

```python

A template is parsed once when a component or operation is declared, and
rendered on every call. Rendering encodes each value as a single path
segment, so an identifier containing ``/`` stays one segment instead of
```

## Context

- **Callers:** not searched: the finding names no single function or class.

Legacy HUNT-001/messages.template-04 · local/endpoint/hunts/001/findings.md:303 · local/endpoint/hunts/001/modules/messages.template.md:309

`endpoint/src/endpoint/messages/template.py:3-4`. module docstring, lines 3-4

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.template.md:119, trace.md:220. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits ab6e2e4.

## Fix

```python
An operation's template is parsed once, when it is declared. A mount's path
and a ``request`` path are parsed each time they are used. Rendering encodes
each value as a single path segment, so an identifier containing ``/`` stays
one segment instead of silently becoming two.
```
  Alone, this passes `tests` (1603 passed, 1 skipped) and ruff. Caching is not worth it for 2 us.

**Trade-offs and behavior changes:**

None. Docstring only.

## Test

None possible beyond reading.

## Verified

confirmed -- `Mount.template` and `fill_address` call `parse` on each use

2026-12-24. The report described a real fault: independent check of the recorded fix follows.

2026-12-24. Independent check passed. Counted calls to `parse`: an operation and a component path once, for two clients, and a `request` path on each call. The docstring says so. Snapshot 52ba996 on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, Pydantic 2.4.2 and msgspec 0.18.4. Baseline: 3475 passed, 1 skipped, 2 xfailed on 3.14.3 and 3461 passed, 15 skipped, 2 xfailed on 3.12.10. A deliberate failure in the copy was caught.
