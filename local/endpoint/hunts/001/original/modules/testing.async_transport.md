# testing.async_transport
Verdict: minor changes
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

None.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 60 | `replace(full, content=b"")` to `full` | related, then full `tests` | survived | testing.transport-02 |
| 2 | 61 | `self.streams.append(opened)` to `pass` | related | caught |  |
| 3 | 54 | `for chunk in chunk_body(full.content):` to `for chunk in chunk_body(full.content)[:1]:` | related | caught |  |

The unmutated copy passed. `related` is test_testing, test_inventory, test_execution, test_client, test_declarations and examples/minecraft/tests.

## Considered and kept
- messages.async_stream-E2 is confirmed here too. The change to this module is part of testing.transport-01.
- The head-content test gap is testing.transport-02.
- It repeats `MockTransport` rather than sharing a base: the docstring's reason (neither may stand in for the other) holds, and the shared part is already `MockRouter`.

## Unproven
None.
