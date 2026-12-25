---
id: CONTRACT-0045
title: "A template built directly has no placeholders"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/template.py:49"
symbol: "PathTemplate.params"
files:
  - "src/endpoint/messages/template.py"
  - "tests/test_messages.py"
  - "tests/public_interface.txt"
depends: []
after: []
known_as:
  - "HUNT-001/messages.template-03"
question: "Fill in a `PathTemplate`'s `params` when they are left out, or make them required? Recommended: Fill them in. The signature stays."
answer: "recommended"
note: ""
commits:
  - "4f6533514f2a686bff29f7d20d3421772e81f31d"
duplicate_of: ""
---

## Problem

`PathTemplate` is public, and `params` defaults to empty. The docstring says `params` holds every name in `template`. `PathTemplate("/a/{id}")` breaks that. `render` then skips the missing check and raises a bare `KeyError`, and `join` allows two `{id}`.

## Evidence

```
PathTemplate("/a/{id}").params                              -> frozenset()
PathTemplate("/a/{id}").render({})                          -> KeyError 'id'
PathTemplate("/a/{id}").join(PathTemplate("/b/{id}"))       -> /a/{id}/b/{id}
```
  The only direct callers, `join` and `fill_address`, always pass `params`.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/template.py:48-50`:

```python
    template: str
    params:   frozenset[str] = field(default_factory=frozenset[str])

```

## Context

- **Callers:** not searched: the finding names no single function or class.

Legacy HUNT-001/messages.template-03 · local/endpoint/hunts/001/findings.md:302 · local/endpoint/hunts/001/modules/messages.template.md:239

`endpoint/src/endpoint/messages/template.py:49`. `PathTemplate.params`, line 49

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.template.md:93, trace.md:219. Raised low, verdict revised, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 4f65335.

## Fix

**The verifier's correction. It wins over the first proposal below:**

Keep the default and fill it in: in `PathTemplate`, `def __post_init__(self) -> None:` / `if not self.params:` / `object.__setattr__(self, "params", frozenset(PARAM_PATTERN.findall(self.template)))`. Tried alone: 1604 passed with a test, ruff and mypy clean, and `tests/public_interface.txt` is untouched. Test: `PathTemplate("/a/{id}").params == frozenset({"id"})`, and `render({})` raises `RequestValidationError`. Wrong non-empty `params` can still be passed, as with the reviewer's fix.

**First proposal:**

Remove the default, so the mistake fails at once.
```python
from dataclasses import dataclass
...
params:   frozenset[str]
```
  Update line 281 of `tests/public_interface.txt` to `(template: str, params: frozenset[str]) -> None`. Alone, with that line, this passes `tests` (1603 passed, 1 skipped), ruff and mypy.

**Trade-offs and behavior changes:**

Public API change. `PathTemplate("/x")` with one argument now raises `TypeError`, even where the path has no placeholder. `parse` is unaffected. A grep of `src`, `tests` and `examples` found no one-argument call. Wrong `params` can still be passed on purpose.

## Test

`tests/test_public_interface.py` records the signature.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

## Verified

revised -- real on a public class, but a smaller fix keeps the signature
