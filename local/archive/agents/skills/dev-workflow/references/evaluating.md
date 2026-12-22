# Evaluating

Answers: what is §2 judged against? What does a verdict look like? How is
the proposed system scored next to the current one?

## The criteria

Two sources, in this order.

1. **Criteria the system under study demands.** A layout proposal and a
   caching proposal are not judged on the same things. Derive the criteria
   from what the system is for and what actually breaks in it, and state
   each one before scoring it.
2. **The project guidelines in applicable `AGENTS.md` files**, as a floor. They apply
   whatever the subject. Read them there; do not restate them.

Cover every criterion whose answer the proposal would change. A criterion
the proposal does not touch is left out rather than scored for completeness,
and a criterion invented to flatter the design is worse than none.

## The verdict

- One verdict per criterion, for the current system and for the proposed
  one.
- A verdict is `meets`, `partially meets`, or `violates`, with the reason
  and the evidence behind it.
- The reason names the thing that earns the verdict. A `partially meets`
  that does not name the part that fails is not a verdict.
- Judge the proposed system as strictly as the current one. A proposal that
  fails its own criteria is revised, not defended.
- Where the current system `meets` a criterion, say so and change nothing on
  its account.

A table is the usual form: criterion, current verdict, proposed verdict,
evidence.

## Scoring honestly

- A criterion the current system fails is a problem for §1 to have named
  already. If §2 is the first place it appears, §1 is incomplete.
- Two verdicts that contradict each other mean one criterion is doing the
  work of two. Split it.
- An unscorable criterion, one where the code does not settle the answer, is
  reported as unscorable with what is missing, never guessed.