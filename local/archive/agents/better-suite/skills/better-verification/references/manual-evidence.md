# Manual evidence

For criteria settled by reading, comparing or observing instead of by an
automated check.

## Record what was seen

Write the observation so another person could look at the same place and agree.

| Field | Good | Not evidence |
|---|---|---|
| `source` | `README.md` lines 40 to 52 at the named revision | "the docs" |
| `observation` | "The command printed two NDJSON lines and exited 0" | "The example looks right" |

- **Documented command:** run it exactly as written, from the state the reader
  would have. Reading it shows that it is documented, not that it works.
- **Comparison:** name both artifacts and the method, such as a diff command.
  Say what you excluded from the comparison.
- **Interface or rendered output:** record the state, the steps and the result.
  Cite the saved capture if there is one.
- **Absence:** state what you searched and how. "No remaining callers" needs
  the search and its scope.

## Limits

- If you inspected a sample, say how it was chosen and keep the claim to it.
- If the artifact cannot be opened, mark the criterion `blocked` and name the
  access that would unblock it.
- If two readers could reasonably disagree, the criterion is ambiguous. Mark it
  `unverified` and ask for the distinction that decides it.
