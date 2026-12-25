---
id: 
title:
severity: <severity>
type: <type>
verified: true / false
where: <path>:<line>
symbol: <name>
files:
  - <path>
depends: []
after: []
known_as: []
question: ""
note: ""
---

## Problem

<What goes wrong, in plain words.>

- **Actual:** <what happens>
- **Expected:** <what should happen, and what says so>
- **Who meets it:** <a named caller, example or API, and why that severity>

## Evidence

```python
<a complete script>
```

```text
<its real output>
```

<The versions it ran on.>

## Cause

<The lines at fault, and how a caller reaches them.>

## Context

- **Callers:** <who uses this code>
- **Same fault elsewhere:** <where, or none>
- **Must keep working:** <behavior the fix could break>

## Fix

```python
<the change>
```

- **Tried:** <yes or no, and the result>
- **Behavior changes:** <what callers will notice>
- **Trade-offs:** <what it costs>
- **Rejected:** <other fixes, and why not>

## Test

<The test to add, where, and what it must catch.>

## Verified