# testing.chunks
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

None.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 10 | `CHUNK_SIZE = 1024` to `CHUNK_SIZE = 7` | related | caught |  |
| 2 | 18 | `for start in range(0, len(content), CHUNK_SIZE)` to `for start in range(0, len(content) + 1, CHUNK_SIZE)` | related | caught |  |
| 3 | 18 | `for start in range(0, len(content), CHUNK_SIZE)` to `for start in range(0, 1)` | related | caught |  |

The unmutated copy passed. `related` is test_testing, test_inventory, test_execution, test_client, test_declarations and examples/minecraft/tests.

## Considered and kept
- Chunks are always 1024 bytes, so a body below that arrives whole, and code that treats one chunk as one message passes here. `iter_lines` is the supported way to split a stream, and `chunk_body` is public for tests of chunk handling.
- `tests/test_testing.py` checks that no piece is empty and the pieces make the body.

## Unproven
- `endpoint.testing.CHUNK_SIZE` is exported, but assigning to it changes nothing, since `chunk_body` reads `endpoint.testing.chunks.CHUNK_SIZE`. No SDK is known to try. Settled by the owner saying whether the size should be settable.
