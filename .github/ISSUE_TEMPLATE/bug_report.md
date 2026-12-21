---
name: Bug report
about: Something the SDK does that it should not, or does not do that it should
labels: bug
---

**Never paste an API key or a team ID.** Redact them from any traceback,
log or configuration you include here.

## What happened

## What you expected

## The smallest code that shows it

```python
```

## The error

If an exception was raised, the class name and the full traceback with
credentials redacted. If it was a `ModelValidationError`, `raw_data` holds
the response the models could not parse — the useful part of it is worth
including, with any id intact.

## Versions

- `scrydex.py`:
- Python:
- OS:

## Did it cost a credit?

Say so if the SDK sent a request it should not have, or spent more than it
reserved. That is the most serious class of bug in this project and it is
triaged first.
