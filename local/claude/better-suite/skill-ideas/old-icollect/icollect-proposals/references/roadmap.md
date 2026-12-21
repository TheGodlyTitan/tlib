# Roadmap

Answers: what makes a phase acceptable? How are phases ordered, and how
large may one be?

## Each phase

- **Independently shippable.** The project works correctly after the phase
  lands, even if no later phase ever does.
- **Has a goal.** One sentence on what is different afterwards.
- **Names its scope.** The modules or files it touches.
- **States its migration.** What changes for existing callers, and how they
  move over.
- **Says how to verify.** A check that shows the phase worked, such as a
  test, a script result, or an observable behaviour.

## Ordering

- Earlier phases carry the least risk and unblock the later ones.
- A breaking change is isolated in its own phase and names its migration
  path.
- Removal of the old system comes last, once nothing depends on it.

## Size

- A phase is small enough to review in one sitting.
- Prefer more small phases over fewer large ones when the work splits
  cleanly.
- Do not plan a phase for work the proposal excluded. A roadmap that
  delivers more than the design proposed is the design growing in secret.
