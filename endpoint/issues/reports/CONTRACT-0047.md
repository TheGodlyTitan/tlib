---
id: CONTRACT-0047
title: "PARAM_PATTERN's docstring promises Python identifiers"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/template.py:32"
symbol: "PARAM_PATTERN"
files:
  - "src/endpoint/messages/template.py"
depends: []
after: []
known_as:
  - "HUNT-001/messages.template-05"
question: ""
answer: ""
note: ""
commits:
  - "e6537cf2276e327d8b045de074dde07d2dd6fb50"
duplicate_of: ""
---

## Problem

It says names follow Python identifiers. The pattern takes ASCII only. `{café}` is refused as malformed, though `café` is a valid identifier.

## Evidence

`"café".isidentifier()` is `True`. `PathTemplate.parse("/{café}")` raises `DefinitionError ... each brace must belong to one {identifier}`.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/template.py:31-33`:

```python
PARAM_PATTERN = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
"""Matches one ``{name}`` placeholder. Names follow Python identifiers."""

```

## Context

- **Callers:** `PARAM_PATTERN` is used at `endpoint/src/endpoint/messages/addresses.py:52`, `endpoint/src/endpoint/messages/template.py:63`, `endpoint/src/endpoint/messages/template.py:146`, `endpoint/src/endpoint/messages/template.py:150`. Found by searching for the name.

Legacy HUNT-001/messages.template-05 · local/endpoint/hunts/001/findings.md:304 · local/endpoint/hunts/001/modules/messages.template.md:367

`endpoint/src/endpoint/messages/template.py:32`. `PARAM_PATTERN`, line 32

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.template.md:138, trace.md:221. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits e6537cf.

## Fix

Change the text, not the pattern: `Names are ASCII identifiers.` Alone, this passes `tests` and ruff.

**Trade-offs and behavior changes:**

None. Docstring only.

## Test

None needed.

## Verified

confirmed -- `{café}` is refused as malformed
