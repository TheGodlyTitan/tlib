# Messages

Answers: What does a record say? Which format specifier does a value
take? How is a fact separated from its consequence?

## Form

One sentence, capitalised, ending in a period. No exclamation marks, no
emoji, no ALL CAPS, no decorative fencing.

Name the subject. A record that says a thing failed without saying
which thing is a record nobody can act on.

```python
# Says what happened and to what.
LOG.warning("Invalid emoji ID for %r (value=%r) — using fallback.", key, value)

# Says nothing.
LOG.warning("Invalid value.")
```

State the outcome, not the intention. "Cache built in 412.30ms" beats
"Building cache". Where a long operation genuinely needs a start
record, the start is DEBUG and the outcome record carries the detail.

An em dash separates the fact from its consequence, which is the house
form for a record that has both: `"Skipping — %s"`, `"using fallback"`,
`"rolled back"`.

Do not restate the logger name in the message. `api.draw.service` is
already on the line, so `"Draw service: rolled..."` repeats it.

## Specifiers

| Specifier | For
|-----------|----
| `%s`      | An ID or a name that reads cleanly bare.
| `%r`      | A value that could be empty, blank, or ambiguous, and so needs quoting.
| `%d`      | A count.
| `%.2f`    | A timing, a size, or a rate.
