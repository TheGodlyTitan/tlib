# Module: testing.chunks

- Stage: verified
- File: endpoint/src/endpoint/testing/chunks.py

## Considered

- Chunks are always 1024 bytes, so a body below that arrives whole, and code that treats one chunk as one message passes here. `iter_lines` is the supported way to split a stream, and `chunk_body` is public for tests of chunk handling.
- `tests/test_testing.py` checks that no piece is empty and the pieces make the body.

Every mutation tried is in `../original/modules/testing.chunks.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* `endpoint.testing.CHUNK_SIZE` is exported, but assigning to it changes nothing, since `chunk_body` reads `endpoint.testing.chunks.CHUNK_SIZE`. No SDK is known to try. Settled by the owner saying whether the size should be settable.
