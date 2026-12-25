---
id: CONTRACT-0048
title: "A malformed mount path is not refused until first use"
type: contract
severity: low
status: fixed
where: "src/endpoint/mounts/mount.py:63"
symbol: "Mount.__init__"
files:
  - "src/endpoint/mounts/mount.py"
  - "tests/test_client.py"
depends: []
after: []
known_as:
  - "HUNT-001/mounts.mount-01"
question: ""
answer: ""
note: ""
commits:
  - "c13815fe0a9c9a4b75bc1f659b47665daca0bba6"
duplicate_of: ""
---

## Problem

`@operation.get("/{bad")` fails when the class is defined. `@namespace(path="/{bad")` defines cleanly and fails only when the mount is read. An SDK with no `check_operations` test ships it.

## Evidence

```python
class M(Client):
    HOST = "https://api.test"
    @namespace(path="/{bad")
    def items(self) -> Items: ...          # no error
M(transport=MockTransport()).items
```
```
DefinitionError path '/{bad' contains a malformed placeholder; each brace must belong to one {identifier}
```
`operations/base.py` line 90 parses an operation's path at declaration.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/mounts/mount.py:62-64`:

```python
        statics: Mapping[str, object],
    ) -> None:
        self.declared = path
```

`endpoint/src/endpoint/mounts/mount.py:135-137`:

```python
        if self.declared is not None:
            return PathTemplate.parse(self.declared)
        return child.path_template()
```

## Context

- **Callers:** `Mount` is used at `endpoint/src/endpoint/mounts/decorators.py:23`, `endpoint/src/endpoint/mounts/decorators.py:29`, `endpoint/src/endpoint/mounts/decorators.py:34`, `endpoint/src/endpoint/mounts/decorators.py:60`, `endpoint/src/endpoint/mounts/decorators.py:70`, `endpoint/src/endpoint/mounts/decorators.py:76`, `endpoint/src/endpoint/mounts/decorators.py:81`, `endpoint/src/endpoint/mounts/decorators.py:98` and 4 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_client.py`, `endpoint/tests/test_core.py`.

Legacy HUNT-001/mounts.mount-01 · local/endpoint/hunts/001/findings.md:310 · local/endpoint/hunts/001/modules/mounts.mount.md:6

`endpoint/src/endpoint/mounts/mount.py:63`, `endpoint/src/endpoint/mounts/mount.py:136`. `Mount.__init__` (line 63); parsed in `template` (line 136)

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/mounts.mount.md:5, trace.md:227. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits c13815f.

## Fix

**Decided when all findings were combined. This wins over the rest:**

- After proposal 022, mounts.decorators-01 covers `@mount` in place of `@namespace` and `@resource`, and mounts.mount-01 parses the path into the field that 022 adds.

**First proposal:**

In `Mount.__init__`:
```python
if path is not None:
    PathTemplate.parse(path)  # refuses a malformed one here
self.declared = path
```

**Trade-offs and behavior changes:**

A module with a broken mount that is never read now fails to import. `repr` and `declared` are unchanged. Runs once per declaration, not per call. Full `tests` folder (1603 passed, 1 skipped), ruff and mypy pass.

## Test

`pytest.raises(DefinitionError, match="malformed")` around the class statement.

The hunt named no test file. `endpoint/tests/test_client.py` is where tests of this code are now.

## Verified

confirmed -- the class defines and the first read raises, on 3.12 and 3.14; fix alone passes suite, ruff, mypy
