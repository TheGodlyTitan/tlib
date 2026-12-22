# Code review

Take the parts the change touches. This is not a form to complete.

## Contracts

- Find the callers of every changed symbol, including tests, exports, templates,
  configuration and string lookups.
- Compare old and new behavior for accepted inputs, return values, defaults,
  exceptions, ordering and side effects.
- Check stored or transmitted data: can old readers handle new output, and the
  reverse?

## Boundaries

- Absent, null, empty, single, duplicate, maximum and malformed input.
- Time zones, units, encodings, rounding and path differences where they occur.
- Input that crosses a trust boundary: validation, injection, access checks and
  secrets in output.

## Failure

- What remains after a failure halfway through? Look for partial files, open
  transactions, held locks and lost errors.
- Is a retry safe? Can it repeat a charge, message or write?
- Does a broad handler hide a failure that callers need to see?

## Integration and cost

- Shared state, caches and generated files that another change also touches.
- New calls inside a loop or behind a property, especially paid or
  rate-limited ones. Passing result checks will not reveal that requests doubled.
- Migrations: the order of code and data changes, and the way back.

## Tests

- Would the new test fail without the change?
- Does it assert the behavior, or only that the code ran?
- Were assertions moved, weakened or skipped?

## Decisions recorded elsewhere

Compare the change with the decisions and criteria that led to it. An agreed item
that no one implemented is a finding.
