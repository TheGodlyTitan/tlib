# Designing

Answers: what must §3 contain? When is an element of the design justified?
What belongs in the exclusions instead?

## Every element earns its place

- Each element of the design answers a problem named in §1. An element with
  no problem behind it is a speculative feature, and it belongs in the
  exclusions list rather than the design.
- Say what each element replaces and what it leaves alone. A design that
  touches everything was never scoped.
- Prefer the smaller change that closes the same problems. If a reduced
  version of the design would do, propose the reduced version.

## What the design states

| Part          | Content
|---------------|--------
| **Shape**     | The modules, data, and boundaries after the change, and which of them are new.
| **Behaviour** | What a caller sees differently, and what is guaranteed not to change.
| **Data**      | Any schema, config, or content change, and whether existing rows or files need converting.
| **Cost**      | What the change makes harder, slower, or more coupled. Every design pays something, and a design that appears to pay nothing has an unexamined cost.

## Rejected alternatives

- Name every alternative seriously considered, with the reason it lost.
  Leaving the system as it is counts as an alternative whenever the system
  is tolerable.
- The reason is a property of the alternative, not a preference. "More code"
  is not a reason. "Needs a second source of truth for the same data" is.
- An alternative rejected for a reason the evidence does not support is
  either researched or presented as an open question.

## Deliberate exclusions

- List what the proposal does not do, each with its reason.
- A problem found in §1 and left unsolved is listed here, not omitted.
  Silence reads as an oversight.
- An exclusion the owner might disagree with is also an open question for
  §5, with the default being to leave it excluded.
