# Module: {module}

- Stage: todo
- File: {file}

## <module>-01: <what goes wrong, in plain words the owner understands alone>

- Severity: <serious, high, medium or low>
- Type: <type>
- Where: `<path>:<line>`, `<symbol>`
- Files: `<source file the fix changes>`, `<test file it changes>`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: none

### Problem

<What a user does, and what goes wrong. Two or three short sentences.>

- **Actual:** <what happens now>
- **Expected:** <what should happen, and what says so: a docstring, guide, test or specification, with its path or link>
- **Who meets it:** <the caller, example or API that hits this, how often, and so why this severity>

### Evidence

```python
<the smallest complete script, with its imports, that shows the problem>
```

```text
<its real output>
```

<The Python and library versions it ran on, and anything that differs between them.>

### Cause

<The path from the input to the wrong result, naming each function as `path:line`, and the exact line or assumption at fault.>

### Context

- **Callers:** <who relies on the code to change, as `path:line`, and what they expect>
- **Same fault elsewhere:** <the async form, sibling classes or copies checked, and which are affected>
- **Must keep working:** <behavior and tests near the fix that a careless change would break>
- **Useful:** <existing helpers, similar code that is right, earlier decisions, or none>

### Fix

<The smallest change that removes the cause, and why it belongs there.>

```python
<a sketch of the changed code>
```

- **Tried:** <no, or what was run with this change and the result>
- **Behavior changes:** <everything a caller could notice, or none>
- **Trade-offs:** <cost, limits, and what stays broken, or none>
- **Rejected:** <the obvious other fix and why it is worse, or none>

### Test

<The test file it belongs in, and what it does and asserts. Say why if no test can show this.>

### Verified

## Checked

What was tested in this module and held up. No suspicions.
